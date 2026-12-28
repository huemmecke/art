#!/usr/bin/env python3
"""Video-Stills neu rendern, mit korrektem Seitenverhältnis.

Viele MP4s sind intern 1080x1080 mit SAR 9:16. Die alten Stills wurden dadurch
quadratisch. Dieses Skript überschreibt nur die __kf-JPEGs neben den Videos.

Quellen:
  work/ready/video/*.mp4
  work/ready/*.mp4
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from paths import data_root  # noqa: E402
from prepare_video_stills import (  # noqa: E402
    VIDEO_EXTS,
    extract_still,
    sample_stamps,
    video_duration,
)


def resolve_root() -> Path:
    root = data_root()
    werk = Path.home() / "CatalogData" / "werkarchiv"
    if not (root / "work" / "ready").is_dir() and (werk / "work" / "ready").is_dir():
        return werk
    return root


def still_is_square(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size == 0:
        return True
    try:
        from PIL import Image

        with Image.open(path) as im:
            w, h = im.size
        return w == h
    except Exception:
        return True


def video_already_fixed(video: Path) -> bool:
    for n in range(1, 5):
        dest = video.with_name(f"{video.stem}__kf{n}.jpg")
        if still_is_square(dest):
            return False
    return True


def list_ready_videos(root: Path) -> list[Path]:
    ready = root / "work" / "ready"
    dirs = [ready / "video", ready]
    out: list[Path] = []
    seen: set[Path] = set()
    for folder in dirs:
        if not folder.is_dir():
            continue
        for p in sorted(folder.iterdir()):
            if p.is_file() and p.suffix.lower() in VIDEO_EXTS and p.resolve() not in seen:
                seen.add(p.resolve())
                out.append(p)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Video-Stills mit korrektem Seitenverhältnis neu rendern")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    root = resolve_root()
    videos = list_ready_videos(root)
    if args.limit and args.limit > 0:
        videos = videos[: args.limit]
    if not videos:
        raise SystemExit("Keine Videos in work/ready oder work/ready/video")

    ok = fail = skipped = 0
    for i, video in enumerate(videos, start=1):
        if video_already_fixed(video):
            skipped += 1
            if i % 25 == 0 or i == len(videos):
                print(f"  {i}/{len(videos)}  ok={ok}  skip={skipped}  fehl={fail}")
            continue
        stamps = sample_stamps(video_duration(video))
        missing = 0
        for n, ts in enumerate(stamps, start=1):
            dest = video.with_name(f"{video.stem}__kf{n}.jpg")
            if not extract_still(video, ts, dest, force=True):
                missing += 1
        if missing:
            fail += 1
            print(f"  !! {video.name}: {missing} Stills fehlgeschlagen")
        else:
            ok += 1
        if i % 25 == 0 or i == len(videos):
            print(f"  {i}/{len(videos)}  ok={ok}  skip={skipped}  fehl={fail}")

    print(f"Fertig: {ok} neu gerendert, {skipped} schon korrigiert, {fail} fehlgeschlagen")
    if fail:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
