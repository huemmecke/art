"""Video ↔ Still Auto-Link: Live-Photo-Stem + Keyframe-Geometrie.

Kein vollständiger Clip-Scan: wenige Snapshots (Anfang/Mitte/Ende),
dann derselbe ORB/Crop-Score wie bei Still-Clustern.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

CAM_STEM_RE = re.compile(
    r"^(?P<prefix>IMG|DSC|_DSC|DCIM)[_-]?(?P<num>\d+)\b",
    re.I,
)
VARIANT_TAIL_RE = re.compile(
    r"(?:\s*\(\d+\))$|(?:__v\d+)$|(?:_[a-f0-9]{8,}(?:-[a-f0-9]+)*)$",
    re.I,
)


def cam_stem_key(name: str) -> str | None:
    """IMG_0614 (2).mp4 / IMG_0614__v1.jpg → img_0614."""
    stem = Path(name).stem
    stem = VARIANT_TAIL_RE.sub("", stem).strip()
    m = CAM_STEM_RE.match(stem)
    if not m:
        return None
    return f"{m.group('prefix').lower()}_{m.group('num')}"


def ffprobe_duration(path: Path) -> float:
    if not shutil.which("ffprobe"):
        return 0.0
    try:
        proc = subprocess.run(
            [
                "ffprobe",
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_format",
                str(path),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 0.0
    if proc.returncode != 0 or not proc.stdout.strip():
        return 0.0
    try:
        import json

        payload = json.loads(proc.stdout)
        return float((payload.get("format") or {}).get("duration") or 0.0)
    except (json.JSONDecodeError, TypeError, ValueError):
        return 0.0


def sample_times(duration: float, *, every_sec: float, max_frames: int) -> list[float]:
    """Anfang / Prozessmitte / Ende — besser als nur Frame 0 bei Timelapses."""
    max_frames = max(1, int(max_frames))
    if duration <= 0.05:
        return [0.0]
    end = max(0.0, duration * 0.98)
    fracs = [0.0, 0.33, 0.66, 0.92]
    times = [min(end, duration * f) for f in fracs]
    step = max(float(every_sec), 0.5)
    t = 0.0
    while t < end and len(times) < max_frames * 2:
        times.append(t)
        t += step
    # unique, sort, cap — immer Ende behalten wenn möglich
    uniq = sorted({round(x, 3) for x in times if 0 <= x <= end})
    if not uniq:
        return [0.0]
    if len(uniq) <= max_frames:
        return uniq
    # gleichmäßig aus der sortierten Liste ziehen inkl. erstem + letztem
    picked = [uniq[0]]
    inner = uniq[1:-1]
    need = max_frames - 2
    if need > 0 and inner:
        for i in range(need):
            idx = int(round(i * (len(inner) - 1) / max(need - 1, 1))) if need > 1 else 0
            picked.append(inner[min(idx, len(inner) - 1)])
    if uniq[-1] not in picked:
        picked.append(uniq[-1])
    return sorted(set(picked))[:max_frames]


def extract_keyframes(
    video: Path,
    out_dir: Path,
    *,
    every_sec: float = 5.0,
    max_frames: int = 4,
) -> list[Path]:
    """Snapshots via ffmpeg (einzelne JPEG-Frames)."""
    if not shutil.which("ffmpeg"):
        print(f"  !! ffmpeg fehlt — kein Keyframe für {video.name}")
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    duration = ffprobe_duration(video)
    times = sample_times(duration, every_sec=every_sec, max_frames=max_frames)
    frames: list[Path] = []
    for i, t in enumerate(times):
        dest = out_dir / f"kf_{i:02d}_{t:.2f}s.jpg"
        if dest.is_file() and dest.stat().st_size > 0:
            frames.append(dest)
            continue
        try:
            proc = subprocess.run(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-ss",
                    f"{t:.3f}",
                    "-i",
                    str(video),
                    "-frames:v",
                    "1",
                    "-q:v",
                    "3",
                    "-y",
                    str(dest),
                ],
                capture_output=True,
                text=True,
                check=False,
                timeout=120,
            )
        except (OSError, subprocess.TimeoutExpired) as err:
            print(f"  !! Keyframe {video.name} @{t:.1f}s: {err}")
            continue
        if proc.returncode != 0 or not dest.is_file() or dest.stat().st_size == 0:
            if dest.exists():
                dest.unlink(missing_ok=True)
            continue
        frames.append(dest)
    return frames


def _cluster_cam_index(clusters: list[list[Path]]) -> dict[str, int]:
    index: dict[str, int] = {}
    for i, members in enumerate(clusters):
        for p in members:
            key = cam_stem_key(p.name)
            if key and key not in index:
                index[key] = i
    return index


def _primary_still(cluster: list[Path]) -> Path:
    """Größte Datei zuerst (wie visual_group Sortierung), Fallback Name."""
    best = cluster[0]
    best_size = -1
    for p in cluster:
        try:
            sz = p.stat().st_size
        except OSError:
            sz = 0
        if sz > best_size:
            best_size = sz
            best = p
    return best


def link_videos_to_clusters(
    videos: list[Path],
    clusters: list[list[Path]],
    *,
    visual_cfg: dict | None = None,
    every_sec: float = 5.0,
    max_frames: int = 4,
    min_score: float = 0.70,
    prefer_filename: bool = True,
    keyframe_root: Path | None = None,
    do_visual: bool = True,
) -> dict[Path, tuple[int, str, float]]:
    """
    video → (cluster_index, method, score).

    method: filename_stem | orb_homography | crop_template | …
    """
    linked: dict[Path, tuple[int, str, float]] = {}
    if not videos or not clusters:
        return linked

    cam_index = _cluster_cam_index(clusters) if prefer_filename else {}

    remaining: list[Path] = []
    for vp in videos:
        key = cam_stem_key(vp.name)
        if prefer_filename and key and key in cam_index:
            linked[vp] = (cam_index[key], "filename_stem", 1.0)
            print(f"    video-link {vp.name} → cluster#{cam_index[key]} (filename_stem)")
        else:
            remaining.append(vp)

    if not remaining or not do_visual or max_frames <= 0:
        if remaining and not do_visual:
            print(f"  video-link: {len(remaining)} ohne Keyframe-Match (visual aus)")
        return linked

    # OpenCV nur für Keyframe-ORB (Mac-venv); Stem-Match braucht es nicht
    from visual_group import DEFAULTS, pair_score, prepare_thumbs

    cfg = {**DEFAULTS, **(visual_cfg or {})}
    primaries = [_primary_still(c) for c in clusters]
    print(f"  video-link: {len(remaining)} Videos per Keyframe gegen {len(primaries)} Still-Cluster…")
    still_thumbs = prepare_thumbs(primaries, cfg)
    still_by_path = {t.path.resolve(): t for t in still_thumbs}
    still_thumbs_ordered = [still_by_path.get(p.resolve()) for p in primaries]

    kf_root = keyframe_root
    for vi, vp in enumerate(remaining, start=1):
        out_dir = (kf_root / vp.stem) if kf_root else (vp.parent / f".keyframes_{vp.stem}")
        frames = extract_keyframes(
            vp, out_dir, every_sec=every_sec, max_frames=max_frames
        )
        if not frames:
            print(f"    video-skip {vp.name} (keine Keyframes)")
            continue
        frame_thumbs = prepare_thumbs(frames, cfg)
        if not frame_thumbs:
            continue

        best_i = -1
        best_score = 0.0
        best_method = "no_match"
        for ft in frame_thumbs:
            for ci, st in enumerate(still_thumbs_ordered):
                if st is None:
                    continue
                score, method = pair_score(ft, st, cfg)
                if score > best_score:
                    best_score = score
                    best_i = ci
                    best_method = method
                    if best_score >= 0.97:
                        break
            if best_score >= 0.97:
                break

        if best_i >= 0 and best_score >= float(min_score):
            linked[vp] = (best_i, best_method, float(best_score))
            print(
                f"    video-link {vp.name} → cluster#{best_i} "
                f"({best_method} {best_score:.2f})  [{vi}/{len(remaining)}]"
            )
        else:
            print(
                f"    video-unmatched {vp.name} "
                f"(best={best_score:.2f})  [{vi}/{len(remaining)}]"
            )

    return linked
