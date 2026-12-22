#!/usr/bin/env python3
"""Neue Gruppenerkennung: zuerst Bilder, dann Videos (4 Screenshots).

Quellen (Originale bleiben liegen):
  $CATALOG_DATA_ROOT/inbox/bilder
  $CATALOG_DATA_ROOT/inbox/videos

Ausgabe:
  $CATALOG_DATA_ROOT/work/ready/{MH-JAHR-UID}…
  $CATALOG_DATA_ROOT/catalog.json
  $CATALOG_DATA_ROOT/reports/group-progress.md
  $CATALOG_DATA_ROOT/reports/group-progress.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
import uuid
from collections import defaultdict
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from assign_work_ids import file_uid  # noqa: E402
from media_meta import read_path_capture  # noqa: E402
from paths import data_root, load_pipeline_config  # noqa: E402
from visual_group import cluster_paths, pair_score, prepare_thumbs  # noqa: E402
from wv import parse_legacy_path  # noqa: E402

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".m4v"}


def now_iso() -> str:
    return dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


def list_media(folder: Path, exts: set[str]) -> list[Path]:
    if not folder.is_dir():
        return []
    out: list[Path] = []
    for p in sorted(folder.rglob("*")):
        if p.is_file() and not p.name.startswith(".") and p.suffix.lower() in exts:
            out.append(p)
    return out


class Progress:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.json_path = root / "reports" / "group-progress.json"
        self.md_path = root / "reports" / "group-progress.md"
        self.state: dict = {
            "started_at": now_iso(),
            "updated_at": now_iso(),
            "phase": "start",
            "message": "",
            "images_total": 0,
            "images_done": 0,
            "image_groups": 0,
            "videos_total": 0,
            "videos_done": 0,
            "videos_linked": 0,
            "videos_unlinked": 0,
            "ready_files": 0,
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
            "# Gruppierung — Fortschritt",
            "",
            f"- Stand: `{s['updated_at']}`",
            f"- Phase: **{s['phase']}**",
            f"- {s.get('message') or '—'}",
            "",
            f"- Bilder: {s['images_done']} / {s['images_total']}",
            f"- Bildgruppen: {s['image_groups']}",
            f"- Videos: {s['videos_done']} / {s['videos_total']}",
            f"- Videos verknüpft: {s['videos_linked']}",
            f"- Videos ohne Treffer: {s['videos_unlinked']}",
            f"- Dateien in work/ready: {s['ready_files']}",
            "",
        ]
        if s["errors"]:
            lines.append("## Fehler")
            lines.append("")
            for e in s["errors"][-20:]:
                lines.append(f"- {e}")
            lines.append("")
        lines.append(f"JSON: `{self.json_path}`")
        lines.append("")
        self.md_path.write_text("\n".join(lines), encoding="utf-8")


def year_for(paths: list[Path]) -> tuple[str, str | None]:
    """Jahr nur aus EXIF/QuickTime. Datei-mtime ist das Kopierdatum und wird ignoriert."""
    trusted: list[tuple] = []
    for p in paths:
        if not p.is_file():
            continue
        info = read_path_capture(p)
        when = info.get("datetime")
        src = info.get("source")
        if when is None or src not in {"exif", "quicktime"}:
            continue
        trusted.append((when, src))
    if not trusted:
        return "XXXX", None
    when, src = min(trusted, key=lambda t: t[0])
    return f"{when.year:04d}", src


def unique_id(primary: Path, used: set[str]) -> str:
    uid = file_uid(primary)
    base = f"MH-{uid}"
    cand = base
    n = 1
    while cand in used:
        cand = f"{base}{n:02d}"
        n += 1
    used.add(cand)
    return cand


def copy_as(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        raise RuntimeError(f"Ziel existiert: {dest}")
    shutil.copy2(src, dest)


def video_duration(path: Path) -> float:
    r = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    try:
        return max(0.1, float((r.stdout or "1").strip()))
    except ValueError:
        return 1.0


def extract_four_frames(video: Path, dest_dir: Path) -> list[Path]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    dur = video_duration(video)
    stamps = [dur * x for x in (0.10, 0.35, 0.60, 0.85)]
    frames: list[Path] = []
    for i, ts in enumerate(stamps, start=1):
        out = dest_dir / f"{i:02d}.jpg"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                f"{ts:.3f}",
                "-i",
                str(video),
                "-frames:v",
                "1",
                "-vf",
                "scale=900:-2",
                str(out),
            ],
            check=True,
            capture_output=True,
        )
        if out.is_file():
            frames.append(out)
    return frames


def best_group_for_frames(
    frames: list[Path],
    group_primaries: list[tuple[str, Path]],
    min_score: float,
    cfg: dict,
) -> tuple[str | None, float]:
    if not frames or not group_primaries:
        return None, 0.0
    thumbs = prepare_thumbs(frames + [p for _, p in group_primaries], cfg)
    by_path = {t.path.resolve(): t for t in thumbs}
    best_id = None
    best = 0.0
    for frame in frames:
        ft = by_path.get(frame.resolve())
        if ft is None:
            continue
        for wid, primary in group_primaries:
            pt = by_path.get(primary.resolve())
            if pt is None:
                continue
            score, _method = pair_score(ft, pt, cfg)
            if score > best:
                best = score
                best_id = wid
    if best >= min_score:
        return best_id, best
    return None, best


def backup_ready(ready: Path) -> Path | None:
    if not ready.exists():
        return None
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = ready.parent / f"ready-backup-{stamp}"
    ready.rename(dest)
    return dest


def main() -> None:
    ap = argparse.ArgumentParser(description="Bilder gruppieren, dann Videos per 4 Screenshots")
    ap.add_argument("--images", type=Path)
    ap.add_argument("--videos", type=Path)
    ap.add_argument("--min-score", type=float, default=0.0)
    ap.add_argument(
        "--images-only",
        action="store_true",
        help="nur Bildgruppen neu bauen, Videos nicht anfassen",
    )
    args = ap.parse_args()

    root = data_root()
    werk = Path.home() / "CatalogData" / "werkarchiv"
    if not (root / "inbox" / "bilder").is_dir() and (werk / "inbox" / "bilder").is_dir():
        root = werk
    img_dir = (args.images or (root / "inbox" / "bilder")).expanduser()
    vid_dir = (args.videos or (root / "inbox" / "videos")).expanduser()
    ready = root / "work" / "ready"
    progress = Progress(root)

    cfg = load_pipeline_config()
    visual_cfg = ((cfg.get("grouping") or {}).get("visual") or {})
    min_score = args.min_score or float(visual_cfg.get("min_score", 0.70))

    images = list_media(img_dir, IMAGE_EXTS)
    videos = list_media(vid_dir, VIDEO_EXTS)
    progress.update(
        phase="scan",
        message=f"Quellen: {img_dir} ({len(images)} Bilder), {vid_dir} ({len(videos)} Videos)",
        images_total=len(images),
        videos_total=len(videos),
    )
    if not images:
        progress.update(phase="error", message=f"Keine Bilder in {img_dir}")
        raise SystemExit(f"Keine Bilder in {img_dir}")

    backup = backup_ready(ready)
    ready.mkdir(parents=True, exist_ok=True)
    if backup:
        progress.update(message=f"Altes ready gesichert nach {backup.name}")

    # Dateiname-Seeds
    seeds: dict[str, list[Path]] = defaultdict(list)
    for p in images:
        ref = parse_legacy_path(p.name)
        seeds[ref.work_id].append(p)

    progress.update(phase="images_group", message="Bildgruppen erkennen (Dateiname + Geometrie)")
    clusters = cluster_paths(
        images,
        cfg=visual_cfg,
        min_score=min_score,
        seed_groups=dict(seeds),
    )
    progress.update(image_groups=len(clusters), images_done=len(images))

    used: set[str] = set()
    works: list[dict] = []
    group_primaries: list[tuple[str, Path]] = []

    progress.update(phase="images_rename", message="Bildgruppen nach work/ready kopieren")
    for i, cluster in enumerate(clusters, start=1):
        cluster = sorted(cluster, key=lambda p: p.name)
        primary_src = cluster[0]
        wid = unique_id(primary_src, used)
        stills = []
        for vi, src in enumerate(cluster):
            asset = wid if vi == 0 else f"{wid}__v{vi}"
            dest = ready / f"{asset}{src.suffix.lower()}"
            copy_as(src, dest)
            stills.append(
                {
                    "asset_id": asset,
                    "path": f"work/ready/{dest.name}",
                    "legacy_name": src.name,
                    "role": "still" if vi == 0 else "still",
                    "variant_index": vi,
                }
            )
        if stills:
            stills[0]["role"] = "frontal"
        works.append(
            {
                "work_id": wid,
                "catalog": {"title": wid, "language": "de"},
                "creation_year": {
                    "value": None,
                    "source": None,
                    "needs_review": True,
                },
                "members": {"stills": stills, "framed": [], "videos": []},
                "enrichment": {"group_method": "visual+filename", "notes": "regroup_inbox Bilder"},
            }
        )
        group_primaries.append((wid, ready / f"{wid}{primary_src.suffix.lower()}"))
        progress.update(
            images_done=min(len(images), sum(len(c) for c in clusters[:i])),
            image_groups=len(works),
            ready_files=len(list(ready.iterdir())),
            message=f"Bildgruppe {i}/{len(clusters)} → {wid}",
        )

    if args.images_only:
        asset_count = sum(len((w.get("members") or {}).get("stills") or []) for w in works)
        catalog = {
            "schema": "huemmecke.catalog/v0",
            "updated_at": now_iso(),
            "work_count": len(works),
            "asset_count": asset_count,
            "works": works,
            "regroup": {"images": str(img_dir), "videos": None, "images_only": True},
        }
        (root / "catalog.json").write_text(
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        progress.update(
            phase="done",
            message=f"Bilder fertig: {len(works)} Gruppen, {asset_count} Assets",
            ready_files=len([p for p in ready.iterdir() if p.is_file()]),
        )
        print(f"Fortschritt: {progress.md_path}")
        return

    # Videos
    progress.update(phase="videos", message="Videos: 4 Screenshots und Zuordnung zu Bildgruppen")
    key_root = root / "derivatives" / "keyframes"
    linked = 0
    unlinked = 0
    work_by_id = {w["work_id"]: w for w in works}

    for vi, video in enumerate(videos, start=1):
        progress.update(
            videos_done=vi - 1,
            message=f"Video {vi}/{len(videos)}: {video.name}",
        )
        try:
            frames = extract_four_frames(video, key_root / video.stem)
        except Exception as exc:
            progress.error(f"{video.name}: Screenshots fehlgeschlagen ({exc})")
            frames = []
        match_id, score = best_group_for_frames(frames, group_primaries, min_score, visual_cfg)
        if match_id and match_id in work_by_id:
            work = work_by_id[match_id]
            nvid = len(work["members"]["videos"])
            asset = match_id if nvid == 0 else f"{match_id}__video{nvid}"
            # wenn Primary-Still schon {id}.jpg heißt, Video darf {id}.mp4 sein
            dest = ready / f"{asset}{video.suffix.lower()}"
            if dest.exists():
                asset = f"{match_id}__video{nvid + 1}"
                dest = ready / f"{asset}{video.suffix.lower()}"
            copy_as(video, dest)
            work["members"]["videos"].append(
                {
                    "asset_id": asset,
                    "path": f"work/ready/{dest.name}",
                    "legacy_name": video.name,
                    "role": "video",
                    "variant_index": nvid,
                    "match_score": round(score, 3),
                    "keyframes": [f"derivatives/keyframes/{video.stem}/{f.name}" for f in frames],
                }
            )
            linked += 1
        else:
            wid = unique_id(video, used)
            dest = ready / f"{wid}{video.suffix.lower()}"
            copy_as(video, dest)
            works.append(
                {
                    "work_id": wid,
                    "catalog": {"title": wid, "language": "de"},
                    "creation_year": {
                        "value": None,
                        "source": None,
                        "needs_review": True,
                    },
                    "members": {
                        "stills": [],
                        "framed": [],
                        "videos": [
                            {
                                "asset_id": wid,
                                "path": f"work/ready/{dest.name}",
                                "legacy_name": video.name,
                                "role": "video",
                                "variant_index": 0,
                                "match_score": round(score, 3),
                                "keyframes": [
                                    f"derivatives/keyframes/{video.stem}/{f.name}" for f in frames
                                ],
                            }
                        ],
                    },
                    "enrichment": {
                        "link_videos_needs_review": True,
                        "notes": "Video ohne sicheren Bildgruppen-Treffer",
                    },
                }
            )
            unlinked += 1
        progress.update(
            videos_done=vi,
            videos_linked=linked,
            videos_unlinked=unlinked,
            ready_files=len([p for p in ready.iterdir() if p.is_file()]),
        )

    asset_count = 0
    for w in works:
        m = w.get("members") or {}
        asset_count += len(m.get("stills") or []) + len(m.get("videos") or [])

    catalog = {
        "schema": "huemmecke.catalog/v0",
        "updated_at": now_iso(),
        "work_count": len(works),
        "asset_count": asset_count,
        "works": works,
        "regroup": {
            "images": str(img_dir),
            "videos": str(vid_dir),
            "run_id": uuid.uuid4().hex[:10],
        },
    }
    (root / "catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    progress.update(
        phase="done",
        message=f"Fertig: {len(works)} Werke, {asset_count} Assets",
        ready_files=len([p for p in ready.iterdir() if p.is_file()]),
    )
    print(f"Fortschritt: {progress.md_path}")
    print(f"Katalog:     {root / 'catalog.json'}")
    print(f"Ready:       {ready}")


if __name__ == "__main__":
    main()
