#!/usr/bin/env python3
"""Werkfotos als WebP in einen eigenen Ordner legen.

Nur Bildgruppen aus work/ready. Video-Stills (__kf) und Master-Videos bleiben draußen.
Originale in work/ready werden nicht verändert.

Ausgabe:
  $CATALOG_DATA_ROOT/derivatives/web/{asset_id}.webp
  reports/image-webp-progress.md
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from build_web_previews import register_heif, resize_to_webp  # noqa: E402
from paths import data_root  # noqa: E402

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".webp"}


def now_iso() -> str:
    return dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


def is_video_still(path: Path) -> bool:
    return "__kf" in path.stem.lower()


def list_artwork_images(ready: Path) -> list[Path]:
    if not ready.is_dir():
        return []
    out: list[Path] = []
    for p in sorted(ready.iterdir()):
        if not p.is_file() or p.name.startswith("."):
            continue
        if p.suffix.lower() not in IMAGE_EXTS:
            continue
        if is_video_still(p):
            continue
        out.append(p)
    return out


class Progress:
    def __init__(self, root: Path) -> None:
        self.md_path = root / "reports" / "image-webp-progress.md"
        self.json_path = root / "reports" / "image-webp-progress.json"
        self.state = {
            "started_at": now_iso(),
            "updated_at": now_iso(),
            "phase": "start",
            "message": "",
            "images_total": 0,
            "images_done": 0,
            "written": 0,
            "skipped": 0,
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
            "# Bild-WebP — Fortschritt",
            "",
            f"- Stand: `{s['updated_at']}`",
            f"- Phase: **{s['phase']}**",
            f"- {s.get('message') or '—'}",
            "",
            f"- Bilder: {s['images_done']} / {s['images_total']}",
            f"- Geschrieben: {s['written']}",
            f"- Übersprungen: {s['skipped']}",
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
    if not (root / "work" / "ready").is_dir() and (werk / "work" / "ready").is_dir():
        return werk
    return root


def main() -> None:
    ap = argparse.ArgumentParser(description="Werkfotos als WebP nach derivatives/web exportieren")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--max-side", type=int, default=1600)
    ap.add_argument("--quality", type=int, default=80)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    register_heif()
    root = resolve_root()
    ready = root / "work" / "ready"
    dest_dir = root / "derivatives" / "web"
    dest_dir.mkdir(parents=True, exist_ok=True)
    progress = Progress(root)

    images = list_artwork_images(ready)
    if args.limit and args.limit > 0:
        images = images[: args.limit]
    progress.update(
        phase="export",
        message=f"Quelle: {ready} → {dest_dir} (ohne Video-Stills)",
        images_total=len(images),
    )
    if not images:
        progress.update(phase="error", message=f"Keine Werkfotos in {ready}")
        raise SystemExit(f"Keine Werkfotos in {ready}")

    written = skipped = 0
    keep = {src.stem for src in images}
    for i, src in enumerate(images, start=1):
        dest = dest_dir / f"{src.stem}.webp"
        if dest.is_file() and dest.stat().st_size > 0 and not args.force:
            skipped += 1
        else:
            try:
                resize_to_webp(src, dest, max_side=args.max_side, quality=args.quality)
                written += 1
            except Exception as exc:
                progress.error(f"{src.name}: {exc}")
        if i % 25 == 0 or i == len(images):
            progress.update(
                images_done=i,
                written=written,
                skipped=skipped,
                message=f"WebP {i}/{len(images)}: {src.name}",
            )

    removed = 0
    for old in dest_dir.glob("*.webp"):
        if old.stem not in keep:
            old.unlink()
            removed += 1

    progress.update(
        phase="done",
        images_done=len(images),
        written=written,
        skipped=skipped,
        message=f"Fertig: {written} geschrieben, {skipped} schon vorhanden, {removed} entfernt",
    )
    print(f"Fortschritt: {progress.md_path}")
    print(f"WebP:        {dest_dir}")
    print(f"Dateien:     {len(list(dest_dir.glob('*.webp')))}")


if __name__ == "__main__":
    main()
