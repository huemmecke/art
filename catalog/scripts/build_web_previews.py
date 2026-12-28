#!/usr/bin/env python3
"""Erzeugt Web-Vorschaubilder für Studio (schnell, klein).

Pro Werk:
  derivatives/preview/{work_id}.webp   — frontal/erstes Still, max_side (default 800)

Pro Still-Asset (optional, --thumbs):
  derivatives/thumb/{asset_id}.webp    — max 400

Pro Video (optional, --posters, braucht ffmpeg):
  derivatives/poster/{asset_id}.webp   — Frame bei 0.1s

Aufruf:
  source catalog/.venv/bin/activate
  export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv
  python catalog/scripts/build_web_previews.py
  python catalog/scripts/build_web_previews.py --force --thumbs --posters
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from paths import data_root, load_pipeline_config  # noqa: E402


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def register_heif() -> None:
    try:
        from PIL import Image

        # Archivscans können größer als Pillows Default-Limit sein.
        Image.MAX_IMAGE_PIXELS = 500_000_000
    except ImportError:
        pass
    try:
        import pillow_heif

        pillow_heif.register_heif_opener()
    except ImportError:
        pass


def resize_to_webp(src: Path, dest: Path, max_side: int, quality: int) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    try:
        from PIL import Image

        register_heif()
        with Image.open(src) as im:
            im = im.convert("RGB")
            w, h = im.size
            scale = max_side / max(w, h) if max(w, h) else 1.0
            if scale < 1.0:
                im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
            im.save(tmp, format="WEBP", quality=quality, method=4)
        tmp.replace(dest)
        return
    except Exception as exc:
        # OpenCV-Fallback (kein WebP-Encoder überall) → JPEG dann cwebp wenn vorhanden
        try:
            import cv2
            import numpy as np

            data = np.fromfile(str(src), dtype=np.uint8)
            img = cv2.imdecode(data, cv2.IMREAD_COLOR)
            if img is None:
                raise RuntimeError(f"nicht lesbar: {src}") from exc
            h, w = img.shape[:2]
            scale = max_side / max(h, w) if max(h, w) else 1.0
            if scale < 1.0:
                img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
            # Versuch WebP via OpenCV
            ok, buf = cv2.imencode(".webp", img, [int(cv2.IMWRITE_WEBP_QUALITY), quality])
            if ok:
                tmp.write_bytes(buf.tobytes())
                tmp.replace(dest)
                return
            # JPEG + cwebp
            ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), max(quality, 80)])
            if not ok:
                raise RuntimeError("jpeg encode failed")
            jpg_tmp = dest.with_suffix(".jpg.tmp")
            jpg_tmp.write_bytes(buf.tobytes())
            if shutil.which("cwebp"):
                subprocess.run(
                    ["cwebp", "-quiet", "-q", str(quality), str(jpg_tmp), "-o", str(tmp)],
                    check=True,
                )
                jpg_tmp.unlink(missing_ok=True)
                tmp.replace(dest)
                return
            # Letzter Ausweg: .jpg statt .webp
            final_jpg = dest.with_suffix(".jpg")
            jpg_tmp.replace(final_jpg)
            raise RuntimeError(f"webp unavailable — wrote {final_jpg.name} instead") from exc
        except Exception as exc2:
            if tmp.exists():
                tmp.unlink(missing_ok=True)
            raise RuntimeError(f"Preview fehlgeschlagen für {src.name}: {exc2}") from exc2


def video_poster_webp(src: Path, dest: Path, max_side: int, quality: int) -> None:
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg fehlt")
    dest.parent.mkdir(parents=True, exist_ok=True)
    jpg_tmp = dest.with_suffix(".jpg.tmp")
    webp_tmp = dest.with_suffix(dest.suffix + ".tmp")
    scale = f"scale='min({max_side},iw)':-2"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-ss",
            "0.1",
            "-i",
            str(src),
            "-frames:v",
            "1",
            "-vf",
            scale,
            str(jpg_tmp),
        ],
        check=True,
        capture_output=True,
    )
    try:
        resize_to_webp(jpg_tmp, dest, max_side=max_side, quality=quality)
    finally:
        jpg_tmp.unlink(missing_ok=True)
        if webp_tmp.exists():
            webp_tmp.unlink(missing_ok=True)


def resolve_media(root: Path, rel: str | None) -> Path | None:
    if not rel:
        return None
    p = Path(rel)
    if not p.is_absolute():
        p = root / p
    return p if p.is_file() else None


def primary_still(work: dict) -> dict | None:
    members = work.get("members") or {}
    stills = list(members.get("stills") or []) + list(members.get("framed") or [])
    if not stills:
        return None
    frontal_id = (work.get("presentation") or {}).get("frontal_asset_id")
    if frontal_id:
        for m in stills:
            if m.get("asset_id") == frontal_id or m.get("role") == "frontal":
                return m
    stills_sorted = sorted(stills, key=lambda s: int(s.get("variant_index") or 0))
    return stills_sorted[0]


def all_stills(work: dict) -> list[dict]:
    members = work.get("members") or {}
    return list(members.get("stills") or []) + list(members.get("framed") or [])


def all_videos(work: dict) -> list[dict]:
    return list((work.get("members") or {}).get("videos") or [])


def main() -> None:
    ap = argparse.ArgumentParser(description="WebP-Vorschaubilder für Studio")
    ap.add_argument("--force", action="store_true", help="vorhandene Dateien überschreiben")
    ap.add_argument("--thumbs", action="store_true", help="auch derivatives/thumb/{asset_id}.webp")
    ap.add_argument("--posters", action="store_true", help="Video-Poster via ffmpeg")
    ap.add_argument("--max-side", type=int, default=0, help="Preview max_side (default aus pipeline oder 800)")
    ap.add_argument("--quality", type=int, default=0, help="WebP quality (default 80)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--work-id", action="append", default=[])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    root = data_root()
    cfg = load_pipeline_config()
    deriv = (cfg or {}).get("derivatives") or {}
    web_cfg = deriv.get("web") or {}
    thumb_cfg = deriv.get("thumb") or {}

    preview_max = args.max_side or int(web_cfg.get("max_side") or 800)
    # Web-Profil oft 2048 — für Studio-Grid lieber kleiner, wenn nicht explizit gesetzt
    if not args.max_side and preview_max > 1200:
        preview_max = 800
    thumb_max = int(thumb_cfg.get("max_side") or 400)
    quality = args.quality or int(web_cfg.get("quality") or thumb_cfg.get("quality") or 80)

    catalog_path = root / "catalog.json"
    if not catalog_path.is_file():
        die(f"catalog.json fehlt: {catalog_path}")

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    works = catalog.get("works") or []
    if args.work_id:
        want = set(args.work_id)
        works = [w for w in works if w.get("work_id") in want]
    if args.limit and args.limit > 0:
        works = works[: args.limit]

    preview_dir = root / "derivatives" / "preview"
    thumb_dir = root / "derivatives" / "thumb"
    poster_dir = root / "derivatives" / "poster"
    preview_dir.mkdir(parents=True, exist_ok=True)

    print(f"Web-Previews → {root}")
    print(f"  works: {len(works)}  preview_max={preview_max}  quality={quality}  format=webp")
    if args.thumbs:
        print(f"  thumbs: max={thumb_max} → {thumb_dir}")
    if args.posters:
        print(f"  posters: → {poster_dir}")

    ok = skip = err = 0
    for work in works:
        wid = work.get("work_id") or "?"
        still = primary_still(work)
        src = resolve_media(root, (still or {}).get("path"))
        dest = preview_dir / f"{wid}.webp"
        # Legacy .jpg von Vision behalten wir; Studio sucht webp zuerst
        if dest.exists() and not args.force:
            skip += 1
        elif src is None:
            print(f"  skip {wid}: kein Still")
            skip += 1
        elif args.dry_run:
            print(f"  dry {wid}: {src.name} → {dest.relative_to(root)}")
            ok += 1
        else:
            try:
                resize_to_webp(src, dest, max_side=preview_max, quality=quality)
                print(f"  ok  {wid}: {dest.name} ({dest.stat().st_size // 1024} KiB)")
                ok += 1
            except Exception as exc:
                print(f"  !!  {wid}: {exc}")
                err += 1

        if args.thumbs:
            for m in all_stills(work):
                aid = m.get("asset_id") or Path(m.get("path") or "x").stem
                tsrc = resolve_media(root, m.get("path"))
                tdest = thumb_dir / f"{aid}.webp"
                if tdest.exists() and not args.force:
                    continue
                if tsrc is None:
                    continue
                if args.dry_run:
                    print(f"  dry thumb {aid}")
                    continue
                try:
                    resize_to_webp(tsrc, tdest, max_side=thumb_max, quality=quality)
                except Exception as exc:
                    print(f"  !!  thumb {aid}: {exc}")
                    err += 1

        if args.posters:
            for m in all_videos(work):
                aid = m.get("asset_id") or Path(m.get("path") or "x").stem
                vsrc = resolve_media(root, m.get("path"))
                pdest = poster_dir / f"{aid}.webp"
                if pdest.exists() and not args.force:
                    continue
                if vsrc is None:
                    continue
                if args.dry_run:
                    print(f"  dry poster {aid}")
                    continue
                try:
                    video_poster_webp(vsrc, pdest, max_side=thumb_max, quality=quality)
                    print(f"  ok  poster {aid}")
                except Exception as exc:
                    print(f"  !!  poster {aid}: {exc}")
                    err += 1

    print(f"Fertig: {ok} geschrieben/geplant, {skip} skip, {err} error")
    if err:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
