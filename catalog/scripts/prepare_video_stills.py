#!/usr/bin/env python3
"""Videos vorbereiten: je 4 Stills rendern und zusammen mit dem Master unique umbenennen.

Bildgruppen in work/ready bleiben unverändert. Matching zu den Bildern folgt später
über diese Stills.

Quellen:
  $CATALOG_DATA_ROOT/inbox/videos

Ausgabe (flach, gleiche ID für Video + Stills):
  work/ready/{MH-UID}.mp4
  work/ready/{MH-UID}__kf1.jpg … __kf4.jpg
  catalog.json          — Video-Werke ergänzt, Bildwerke bleiben
  reports/video-stills.json
  reports/video-stills-progress.md
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from assign_work_ids import file_uid  # noqa: E402
from paths import data_root  # noqa: E402

VIDEO_EXTS = {".mp4", ".mov", ".m4v"}
STILL_FRACS = (0.10, 0.35, 0.60, 0.85)
KF_COUNT = 4
# Viele MP4s sind intern 1080x1080 mit SAR 9:16. JPEG hat quadratische Pixel,
# deshalb zuerst SAR anwenden, sonst werden die Stills quadratisch verzerrt.
STILL_VF = (
    "scale=iw*sar:ih,setsar=1,"
    "scale=w='if(gte(iw,ih),min(1280,iw),-2)':h='if(gt(ih,iw),min(1280,ih),-2)'"
)


def now_iso() -> str:
    return dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


def list_videos(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    out: list[Path] = []
    for p in sorted(folder.rglob("*")):
        if p.is_file() and not p.name.startswith(".") and p.suffix.lower() in VIDEO_EXTS:
            out.append(p)
    return out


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


def still_names(wid: str) -> list[str]:
    return [f"{wid}__kf{i}.jpg" for i in range(1, KF_COUNT + 1)]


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
        return max(0.05, float((r.stdout or "1").strip()))
    except ValueError:
        return 1.0


def sample_stamps(duration: float) -> list[float]:
    """Vier Zeitpunkte, mit Abstand zum Dateiende (Seek-Fehler bei kurzen Clips)."""
    dur = max(float(duration), 0.05)
    end = max(0.0, dur - 0.04)
    stamps: list[float] = []
    for frac in STILL_FRACS:
        t = min(end, max(0.0, dur * frac))
        stamps.append(round(t, 3))
    # Kurze Clips: Zeitpunkte dürfen nicht alle auf denselben Frame fallen
    uniq: list[float] = []
    for t in stamps:
        if not uniq or abs(t - uniq[-1]) >= 0.02:
            uniq.append(t)
    while len(uniq) < KF_COUNT:
        # gleichmäßig nachziehen, sonst denselben letzten Frame wiederholen
        step = end / max(KF_COUNT - 1, 1) if end > 0 else 0.0
        cand = round(min(end, step * len(uniq)), 3)
        if uniq and abs(cand - uniq[-1]) < 0.02:
            cand = round(min(end, uniq[-1] + 0.02), 3)
        uniq.append(cand)
    return uniq[:KF_COUNT]


def _ffmpeg_frame(video: Path, ts: float, dest: Path, *, accurate: bool) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp.jpg")
    if tmp.exists():
        tmp.unlink()
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    if not accurate:
        cmd += ["-ss", f"{ts:.3f}", "-i", str(video)]
    else:
        cmd += ["-i", str(video), "-ss", f"{ts:.3f}"]
    cmd += [
        "-frames:v",
        "1",
        "-vf",
        STILL_VF,
        "-q:v",
        "3",
        str(tmp),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        if tmp.exists():
            tmp.unlink()
        return False
    if proc.returncode != 0 or not tmp.is_file() or tmp.stat().st_size == 0:
        if tmp.exists():
            tmp.unlink()
        return False
    tmp.replace(dest)
    return True


def extract_still(video: Path, ts: float, dest: Path, *, force: bool = False) -> bool:
    if not force and dest.is_file() and dest.stat().st_size > 0:
        return True
    if _ffmpeg_frame(video, ts, dest, accurate=False):
        return True
    if _ffmpeg_frame(video, ts, dest, accurate=True):
        return True
    # Letzter Versuch: Anfang des Clips
    if ts > 0 and _ffmpeg_frame(video, 0.0, dest, accurate=True):
        return True
    return False


def copy_as(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        if dest.stat().st_size == src.stat().st_size:
            return
        raise RuntimeError(f"Ziel existiert: {dest}")
    shutil.copy2(src, dest)


def collect_used_ids(catalog: dict, ready: Path) -> set[str]:
    used: set[str] = set()
    for work in catalog.get("works") or []:
        wid = work.get("work_id")
        if wid:
            used.add(str(wid))
    if ready.is_dir():
        for p in ready.iterdir():
            if not p.is_file() or p.name.startswith("."):
                continue
            stem = p.stem
            for sep in ("__kf", "__v", "__video"):
                if sep in stem:
                    stem = stem.split(sep, 1)[0]
                    break
            if stem:
                used.add(stem)
    return used


class Progress:
    def __init__(self, root: Path) -> None:
        self.json_path = root / "reports" / "video-stills-progress.json"
        self.md_path = root / "reports" / "video-stills-progress.md"
        self.state: dict = {
            "started_at": now_iso(),
            "updated_at": now_iso(),
            "phase": "start",
            "message": "",
            "videos_total": 0,
            "videos_done": 0,
            "videos_ok": 0,
            "videos_partial": 0,
            "videos_failed": 0,
            "stills_written": 0,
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
            "# Video-Stills — Fortschritt",
            "",
            f"- Stand: `{s['updated_at']}`",
            f"- Phase: **{s['phase']}**",
            f"- {s.get('message') or '—'}",
            "",
            f"- Videos: {s['videos_done']} / {s['videos_total']}",
            f"- Vollständig (Video + 4 Stills): {s['videos_ok']}",
            f"- Teilweise: {s['videos_partial']}",
            f"- Fehlgeschlagen: {s['videos_failed']}",
            f"- Stills geschrieben: {s['stills_written']}",
            "",
        ]
        if s["errors"]:
            lines.append("## Fehler")
            lines.append("")
            for e in s["errors"][-30:]:
                lines.append(f"- {e}")
            lines.append("")
        lines.append(f"JSON: `{self.json_path}`")
        lines.append("")
        self.md_path.write_text("\n".join(lines), encoding="utf-8")


def load_catalog(path: Path) -> dict:
    if not path.is_file():
        return {
            "schema": "huemmecke.catalog/v0",
            "updated_at": now_iso(),
            "work_count": 0,
            "asset_count": 0,
            "works": [],
        }
    return json.loads(path.read_text(encoding="utf-8"))


def existing_video_index(catalog: dict) -> dict[str, dict]:
    """legacy_name → work"""
    out: dict[str, dict] = {}
    for work in catalog.get("works") or []:
        for m in (work.get("members") or {}).get("videos") or []:
            legacy = (m.get("legacy_name") or "").strip()
            if legacy:
                out[legacy] = work
    return out


def package_complete(ready: Path, wid: str, video_ext: str) -> bool:
    video = ready / f"{wid}{video_ext}"
    if not video.is_file():
        return False
    return all((ready / name).is_file() and (ready / name).stat().st_size > 0 for name in still_names(wid))


def recount(catalog: dict) -> None:
    works = catalog.get("works") or []
    assets = 0
    for w in works:
        m = w.get("members") or {}
        assets += len(m.get("stills") or []) + len(m.get("framed") or []) + len(m.get("videos") or [])
    catalog["work_count"] = len(works)
    catalog["asset_count"] = assets
    catalog["updated_at"] = now_iso()


def write_manifest(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"updated_at": now_iso(), "count": len(rows), "videos": rows}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def resolve_root() -> Path:
    root = data_root()
    werk = Path.home() / "CatalogData" / "werkarchiv"
    if not (root / "inbox" / "videos").is_dir() and (werk / "inbox" / "videos").is_dir():
        return werk
    return root


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Je Video 4 Stills rendern und zusammen mit dem Master unique umbenennen"
    )
    ap.add_argument("--videos", type=Path)
    ap.add_argument("--limit", type=int, default=0, help="nur die ersten N Videos (Test)")
    args = ap.parse_args()

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("ffmpeg/ffprobe fehlt")

    root = resolve_root()
    vid_dir = (args.videos or (root / "inbox" / "videos")).expanduser()
    ready = root / "work" / "ready"
    ready.mkdir(parents=True, exist_ok=True)
    catalog_path = root / "catalog.json"
    catalog = load_catalog(catalog_path)
    progress = Progress(root)

    videos = list_videos(vid_dir)
    if args.limit and args.limit > 0:
        videos = videos[: args.limit]
    progress.update(
        phase="scan",
        message=f"Quelle: {vid_dir} ({len(videos)} Videos). Bildgruppen in work/ready bleiben.",
        videos_total=len(videos),
    )
    if not videos:
        progress.update(phase="error", message=f"Keine Videos in {vid_dir}")
        raise SystemExit(f"Keine Videos in {vid_dir}")

    used = collect_used_ids(catalog, ready)
    by_legacy = existing_video_index(catalog)
    manifest: list[dict] = []
    ok = partial = failed = stills_written = 0

    for i, video in enumerate(videos, start=1):
        progress.update(
            phase="videos",
            videos_done=i - 1,
            message=f"Video {i}/{len(videos)}: {video.name}",
        )
        ext = video.suffix.lower()
        existing = by_legacy.get(video.name)
        if existing and existing.get("work_id"):
            wid = str(existing["work_id"])
            used.add(wid)
        else:
            wid = unique_id(video, used)

        dest_video = ready / f"{wid}{ext}"
        try:
            copy_as(video, dest_video)
        except Exception as exc:
            progress.error(f"{video.name}: Video kopieren fehlgeschlagen ({exc})")
            failed += 1
            progress.update(videos_failed=failed, videos_done=i)
            continue

        stamps = sample_stamps(video_duration(video))
        still_paths: list[Path] = []
        missing = 0
        for n, ts in enumerate(stamps, start=1):
            dest_still = ready / f"{wid}__kf{n}.jpg"
            existed = dest_still.is_file() and dest_still.stat().st_size > 0
            if extract_still(video, ts, dest_still):
                still_paths.append(dest_still)
                if not existed:
                    stills_written += 1
            else:
                missing += 1
                progress.error(f"{video.name}: Still {n} @ {ts:.3f}s fehlgeschlagen")

        still_members = []
        for n, p in enumerate(still_paths, start=1):
            still_members.append(
                {
                    "asset_id": f"{wid}__kf{n}",
                    "path": f"work/ready/{p.name}",
                    "legacy_name": video.name,
                    "role": "keyframe",
                    "variant_index": n,
                    "source_video": f"work/ready/{dest_video.name}",
                }
            )
        video_member = {
            "asset_id": wid,
            "path": f"work/ready/{dest_video.name}",
            "legacy_name": video.name,
            "role": "video",
            "variant_index": 0,
            "keyframes": [f"work/ready/{p.name}" for p in still_paths],
        }

        if existing:
            members = existing.setdefault("members", {})
            members["videos"] = [video_member]
            # Bild-Stills dieses Werks nicht anfassen; Keyframes ersetzen
            kept = [
                s
                for s in (members.get("stills") or [])
                if (s.get("role") or "") != "keyframe"
            ]
            members["stills"] = kept + still_members
            existing["enrichment"] = {
                **(existing.get("enrichment") or {}),
                "group_method": "video-stills-prep",
                "notes": "Video + Stills vorbereitet, Matching zu Bildgruppen folgt",
                "video_stills_ready": missing == 0 and len(still_paths) == KF_COUNT,
            }
        else:
            work = {
                "work_id": wid,
                "catalog": {"title": wid, "language": "de"},
                "creation_year": {"value": None, "source": None, "needs_review": True},
                "members": {
                    "stills": still_members,
                    "framed": [],
                    "videos": [video_member],
                },
                "enrichment": {
                    "group_method": "video-stills-prep",
                    "notes": "Video + Stills vorbereitet, Matching zu Bildgruppen folgt",
                    "video_stills_ready": missing == 0 and len(still_paths) == KF_COUNT,
                    "link_videos_needs_review": True,
                },
            }
            catalog.setdefault("works", []).append(work)
            by_legacy[video.name] = work

        if missing == 0 and len(still_paths) == KF_COUNT:
            ok += 1
        elif still_paths:
            partial += 1
        else:
            failed += 1

        manifest.append(
            {
                "legacy_name": video.name,
                "work_id": wid,
                "video": f"work/ready/{dest_video.name}",
                "stills": [f"work/ready/{p.name}" for p in still_paths],
                "complete": missing == 0 and len(still_paths) == KF_COUNT,
            }
        )

        if i % 10 == 0 or i == len(videos):
            recount(catalog)
            catalog.setdefault("regroup", {})
            catalog["regroup"]["video_stills"] = {
                "source": str(vid_dir),
                "prepared": i,
                "complete": ok,
            }
            catalog_path.write_text(
                json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            write_manifest(root / "reports" / "video-stills.json", manifest)

        progress.update(
            videos_done=i,
            videos_ok=ok,
            videos_partial=partial,
            videos_failed=failed,
            stills_written=stills_written,
        )

    recount(catalog)
    catalog.setdefault("regroup", {})
    catalog["regroup"]["video_stills"] = {
        "source": str(vid_dir),
        "prepared": len(videos),
        "complete": ok,
        "matching": "pending",
    }
    catalog_path.write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_manifest(root / "reports" / "video-stills.json", manifest)
    progress.update(
        phase="done",
        message=f"Fertig: {ok} vollständig, {partial} teilweise, {failed} fehlgeschlagen",
        videos_done=len(videos),
        videos_ok=ok,
        videos_partial=partial,
        videos_failed=failed,
        stills_written=stills_written,
    )
    print(f"Fortschritt: {progress.md_path}")
    print(f"Manifest:    {root / 'reports' / 'video-stills.json'}")
    print(f"Katalog:     {catalog_path}")
    print(f"Ready:       {ready}")


if __name__ == "__main__":
    main()
