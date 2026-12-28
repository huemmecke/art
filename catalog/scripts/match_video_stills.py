#!/usr/bin/env python3
"""Videos über ihre 4 Stills den Bildgruppen zuordnen.

Voraussetzungen:
  work/ready enthält Bildgruppen und Video-Pakete (MH-UID.mp4 + __kf1..4.jpg)

Bildgruppen bleiben. Ein Video darf keine zwei Bildgruppen verbinden.
Unsichere Treffer bleiben eigene Video-Werke.

Fortschritt: reports/video-match-progress.md
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from paths import data_root, load_pipeline_config  # noqa: E402

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".m4v"}
TOP_CANDIDATES = 24
MARGIN = 0.04


def now_iso() -> str:
    return dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


def is_keyframe_member(member: dict) -> bool:
    role = str(member.get("role") or "")
    path = str(member.get("path") or "")
    asset = str(member.get("asset_id") or "")
    return role == "keyframe" or "__kf" in Path(path).stem or "__kf" in asset


def artwork_stills(work: dict) -> list[dict]:
    members = work.get("members") or {}
    out = []
    for m in list(members.get("stills") or []) + list(members.get("framed") or []):
        if is_keyframe_member(m):
            continue
        if Path(m.get("path") or "").suffix.lower() in IMAGE_EXTS:
            out.append(m)
    return out


def is_image_work(work: dict) -> bool:
    return bool(artwork_stills(work))


def is_video_package(work: dict) -> bool:
    videos = (work.get("members") or {}).get("videos") or []
    return bool(videos) and not is_image_work(work)


def decide_match(
    frame_hits: list[tuple[str | None, float]],
    *,
    min_score: float,
    margin: float = MARGIN,
) -> tuple[str | None, float, str]:
    """Mehrheit der 4 Stills. Zwei starke Bildgruppen → kein Match."""
    strong = [(wid, score) for wid, score in frame_hits if wid and score >= min_score]
    best_any = max((score for _wid, score in frame_hits), default=0.0)
    if not strong:
        return None, best_any, "kein_treffer"

    by_work: dict[str, list[float]] = defaultdict(list)
    for wid, score in strong:
        by_work[wid].append(score)
    ranked = sorted(by_work.items(), key=lambda kv: (len(kv[1]), max(kv[1])), reverse=True)
    best_id, best_scores = ranked[0]
    if len(ranked) > 1:
        _sid, second_scores = ranked[1]
        if len(second_scores) >= 2 and len(best_scores) <= 2:
            return None, max(best_scores), "zwei_gruppen"
        if max(second_scores) >= max(best_scores) - margin and len(best_scores) == 1:
            return None, max(best_scores), "knapp"
    return best_id, max(best_scores), "match"


class Progress:
    def __init__(self, root: Path) -> None:
        self.json_path = root / "reports" / "video-match-progress.json"
        self.md_path = root / "reports" / "video-match-progress.md"
        self.state = {
            "started_at": now_iso(),
            "updated_at": now_iso(),
            "phase": "start",
            "message": "",
            "videos_total": 0,
            "videos_done": 0,
            "linked": 0,
            "unlinked": 0,
            "errors": [],
        }
        self.flush()

    def update(self, **kwargs) -> None:
        self.state.update(kwargs)
        self.state["updated_at"] = now_iso()
        self.flush()

    def error(self, msg: str) -> None:
        self.state["errors"].append(msg)
        self.flush()

    def flush(self) -> None:
        self.json_path.parent.mkdir(parents=True, exist_ok=True)
        self.json_path.write_text(
            json.dumps(self.state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        s = self.state
        lines = [
            "# Video-Matching — Fortschritt",
            "",
            f"- Stand: `{s['updated_at']}`",
            f"- Phase: **{s['phase']}**",
            f"- {s.get('message') or '—'}",
            "",
            f"- Videos: {s['videos_done']} / {s['videos_total']}",
            f"- Zugeordnet: {s['linked']}",
            f"- Ohne Treffer: {s['unlinked']}",
            "",
        ]
        if s["errors"]:
            lines.append("## Fehler")
            lines.append("")
            for e in s["errors"][-20:]:
                lines.append(f"- {e}")
            lines.append("")
        self.md_path.write_text("\n".join(lines), encoding="utf-8")


def resolve_root() -> Path:
    root = data_root()
    werk = Path.home() / "CatalogData" / "werkarchiv"
    if not (root / "catalog.json").is_file() and (werk / "catalog.json").is_file():
        return werk
    return root


def move_file(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.resolve() == dest.resolve():
        return
    if dest.exists():
        raise RuntimeError(f"Ziel existiert: {dest}")
    src.rename(dest)


def next_video_asset(work_id: str, existing: list[dict], ready: Path, ext: str) -> str:
    used = {str(m.get("asset_id") or "") for m in existing}
    if work_id not in used and not (ready / f"{work_id}{ext}").exists():
        return work_id
    n = 1
    while True:
        cand = f"{work_id}__video{n}"
        if cand not in used and not (ready / f"{cand}{ext}").exists():
            return cand
        n += 1


def hist_rank(frame, images: list, top: int) -> list:
    import cv2

    scored = []
    for img in images:
        ha = cv2.calcHist([frame.bgr], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256])
        hb = cv2.calcHist([img.bgr], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256])
        cv2.normalize(ha, ha)
        cv2.normalize(hb, hb)
        scored.append((float(cv2.compareHist(ha, hb, cv2.HISTCMP_CORREL)), img))
    scored.sort(key=lambda t: t[0], reverse=True)
    return [img for _s, img in scored[:top]]


def best_image_for_frame(frame, images: list, path_to_work: dict[Path, str], cfg: dict, min_score: float):
    from visual_group import pair_score

    best_id = None
    best = 0.0
    for img in hist_rank(frame, images, TOP_CANDIDATES):
        score, _method = pair_score(frame, img, cfg)
        if score > best:
            best = score
            best_id = path_to_work.get(img.path.resolve())
    if best >= min_score:
        return best_id, best
    return None, best


def recount(catalog: dict) -> None:
    works = catalog.get("works") or []
    assets = 0
    for w in works:
        m = w.get("members") or {}
        assets += len(m.get("stills") or []) + len(m.get("framed") or []) + len(m.get("videos") or [])
    catalog["work_count"] = len(works)
    catalog["asset_count"] = assets
    catalog["updated_at"] = now_iso()


def main() -> None:
    ap = argparse.ArgumentParser(description="Videos per 4 Stills den Bildgruppen zuordnen")
    ap.add_argument("--min-score", type=float, default=0.0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    root = resolve_root()
    catalog_path = root / "catalog.json"
    if not catalog_path.is_file():
        raise SystemExit(f"catalog.json fehlt: {catalog_path}")
    ready = root / "work" / "ready"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    progress = Progress(root)

    cfg = load_pipeline_config()
    visual_cfg = ((cfg.get("grouping") or {}).get("visual") or {})
    min_score = args.min_score or float(visual_cfg.get("min_score", 0.70))

    works = catalog.get("works") or []
    image_works = [w for w in works if is_image_work(w)]
    video_works = [w for w in works if is_video_package(w)]
    if args.limit and args.limit > 0:
        video_works = video_works[: args.limit]

    progress.update(
        phase="scan",
        message=f"{len(image_works)} Bildgruppen, {len(video_works)} Video-Pakete",
        videos_total=len(video_works),
    )
    if not image_works:
        raise SystemExit("Keine Bildgruppen im Katalog")
    if not video_works:
        raise SystemExit("Keine unzugeordneten Video-Pakete")

    image_paths: list[Path] = []
    path_to_work: dict[Path, str] = {}
    for work in image_works:
        wid = str(work.get("work_id") or "")
        for m in artwork_stills(work):
            p = root / str(m.get("path") or "")
            if p.is_file():
                image_paths.append(p)
                path_to_work[p.resolve()] = wid

    from visual_group import prepare_thumbs

    progress.update(phase="thumbs", message=f"Thumbnails für {len(image_paths)} Werkfotos")
    image_thumbs = prepare_thumbs(image_paths, visual_cfg)
    if not image_thumbs:
        raise SystemExit("Keine lesbaren Werkfotos")

    if not args.dry_run:
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(catalog_path, root / f"catalog.json.bak-match-{stamp}")

    work_by_id = {str(w.get("work_id")): w for w in works}
    linked = unlinked = 0
    removed_ids: set[str] = set()

    def persist() -> None:
        catalog["works"] = [
            w
            for w in works
            if str(w.get("work_id")) not in removed_ids
            and (is_image_work(w) or is_video_package(w))
        ]
        recount(catalog)
        catalog.setdefault("regroup", {})["video_match"] = {
            "linked": linked,
            "unlinked": unlinked,
            "min_score": min_score,
        }
        catalog_path.write_text(
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    for i, vwork in enumerate(video_works, start=1):
        vid = str(vwork.get("work_id") or "")
        videos = list((vwork.get("members") or {}).get("videos") or [])
        stills = [m for m in ((vwork.get("members") or {}).get("stills") or []) if is_keyframe_member(m)]
        progress.update(videos_done=i - 1, message=f"Video {i}/{len(video_works)}: {vid}")
        if not videos:
            unlinked += 1
            continue

        kf_paths = []
        for m in stills:
            p = root / str(m.get("path") or "")
            if p.is_file():
                kf_paths.append(p)
        if not kf_paths:
            progress.error(f"{vid}: keine Stills")
            unlinked += 1
            continue

        frame_thumbs = prepare_thumbs(kf_paths, visual_cfg)
        frame_hits: list[tuple[str | None, float]] = []
        for ft in frame_thumbs:
            frame_hits.append(best_image_for_frame(ft, image_thumbs, path_to_work, visual_cfg, min_score))
        match_id, score, reason = decide_match(frame_hits, min_score=min_score)

        if not match_id or match_id not in work_by_id:
            unlinked += 1
            progress.update(videos_done=i, linked=linked, unlinked=unlinked)
            continue

        target = work_by_id[match_id]
        if args.dry_run:
            print(f"  dry {vid} → {match_id} ({score:.2f}, {reason})")
            linked += 1
            progress.update(videos_done=i, linked=linked, unlinked=unlinked)
            continue

        try:
            target_videos = list((target.setdefault("members", {})).setdefault("videos", []))
            moved_videos = []
            for nvid, vm in enumerate(videos):
                src = root / str(vm.get("path") or "")
                ext = src.suffix.lower() or ".mp4"
                asset = next_video_asset(match_id, target_videos + moved_videos, ready, ext)
                dest = ready / f"{asset}{ext}"
                if src.is_file():
                    move_file(src, dest)
                kf_out = []
                prefix = asset
                for kn, km in enumerate(stills, start=1):
                    ksrc = root / str(km.get("path") or "")
                    kdest = ready / f"{prefix}__kf{kn}.jpg"
                    if ksrc.is_file():
                        move_file(ksrc, kdest)
                    kf_out.append(
                        {
                            "asset_id": f"{prefix}__kf{kn}",
                            "path": f"work/ready/{kdest.name}",
                            "legacy_name": km.get("legacy_name") or vm.get("legacy_name"),
                            "role": "keyframe",
                            "variant_index": kn,
                            "source_video": f"work/ready/{dest.name}",
                        }
                    )
                moved_videos.append(
                    {
                        "asset_id": asset,
                        "path": f"work/ready/{dest.name}",
                        "legacy_name": vm.get("legacy_name"),
                        "role": "video",
                        "variant_index": len(target_videos) + nvid,
                        "match_score": round(score, 3),
                        "keyframes": [k["path"] for k in kf_out],
                    }
                )
                target.setdefault("members", {}).setdefault("stills", []).extend(kf_out)
            target["members"]["videos"] = target_videos + moved_videos
            target.setdefault("enrichment", {})["video_match"] = {
                "from": vid,
                "score": round(score, 3),
                "reason": reason,
            }
            removed_ids.add(vid)
            linked += 1
        except Exception as exc:
            progress.error(f"{vid}: {exc}")
            unlinked += 1

        progress.update(videos_done=i, linked=linked, unlinked=unlinked)
        if not args.dry_run and i % 10 == 0:
            persist()

    if not args.dry_run:
        persist()

    progress.update(
        phase="done",
        videos_done=len(video_works),
        linked=linked,
        unlinked=unlinked,
        message=f"Fertig: {linked} zugeordnet, {unlinked} ohne Treffer",
    )
    print(f"Fortschritt: {progress.md_path}")
    print(f"Katalog:     {catalog_path}")


if __name__ == "__main__":
    main()
