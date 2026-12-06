#!/usr/bin/env python3
"""Frontalansicht aus Stills ableiten (Dokumenten-Warp) und in catalog.json taggen.

Ausgabe: work/ready/{work_id}__frontal.jpg
Meta: work.presentation.{frontal_asset_id,status,confidence,source,needs_review}
EXIF vom Quellbild wird best-effort kopiert (piexif).
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

import cv2
import numpy as np

from paths import data_root, load_pipeline_config

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def resolve_member(root: Path, rel: str) -> Path | None:
    p = Path(rel)
    if not p.is_absolute():
        p = root / p
    return p if p.is_file() else None


def load_bgr(path: Path, max_side: int = 2400) -> np.ndarray | None:
    data = np.fromfile(str(path), dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        try:
            from PIL import Image

            try:
                import pillow_heif

                pillow_heif.register_heif_opener()
            except ImportError:
                pass
            with Image.open(path) as im:
                im = im.convert("RGB")
                arr = np.array(im)
                img = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        except Exception:
            return None
    h, w = img.shape[:2]
    side = max(h, w)
    if side > max_side:
        scale = max_side / side
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return img


def order_quad(pts: np.ndarray) -> np.ndarray:
    pts = pts.reshape(4, 2).astype(np.float32)
    s = pts.sum(axis=1)
    diff = np.diff(pts, axis=1).reshape(-1)
    tl = pts[np.argmin(s)]
    br = pts[np.argmax(s)]
    tr = pts[np.argmin(diff)]
    bl = pts[np.argmax(diff)]
    return np.array([tl, tr, br, bl], dtype=np.float32)


def quad_score(approx: np.ndarray, img_area: float) -> float | None:
    if len(approx) != 4:
        return None
    area = abs(cv2.contourArea(approx))
    if area < img_area * 0.08:
        return None
    peri = cv2.arcLength(approx, True)
    if peri <= 0:
        return None
    # Nähe zu Rechteck: Fläche vs. Bounding-Rect
    rect = cv2.minAreaRect(approx)
    rw, rh = rect[1]
    if rw < 1 or rh < 1:
        return None
    rect_area = rw * rh
    fill = float(area / rect_area) if rect_area else 0.0
    cover = float(area / img_area)
    # Aspect nicht extrem (Nadel)
    aspect = max(rw, rh) / max(min(rw, rh), 1e-6)
    if aspect > 4.5:
        return None
    return cover * 0.55 + fill * 0.45


def find_best_quad(gray: np.ndarray) -> tuple[np.ndarray | None, float]:
    img_area = float(gray.shape[0] * gray.shape[1])
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    best_pts = None
    best_score = 0.0
    for method in ("canny", "adaptive"):
        if method == "canny":
            edges = cv2.Canny(blur, 50, 150)
            edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)
        else:
            edges = cv2.adaptiveThreshold(
                blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 7
            )
        contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        contours = sorted(contours, key=cv2.contourArea, reverse=True)[:40]
        for cnt in contours:
            peri = cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)
            sc = quad_score(approx, img_area)
            if sc is None:
                continue
            if sc > best_score:
                best_score = sc
                best_pts = order_quad(approx)
    return best_pts, best_score


def warp_frontal(bgr: np.ndarray, quad: np.ndarray) -> np.ndarray:
    (tl, tr, br, bl) = quad
    width_a = np.linalg.norm(br - bl)
    width_b = np.linalg.norm(tr - tl)
    height_a = np.linalg.norm(tr - br)
    height_b = np.linalg.norm(tl - bl)
    max_w = int(max(width_a, width_b))
    max_h = int(max(height_a, height_b))
    max_w = max(max_w, 64)
    max_h = max(max_h, 64)
    dst = np.array(
        [[0, 0], [max_w - 1, 0], [max_w - 1, max_h - 1], [0, max_h - 1]],
        dtype=np.float32,
    )
    m = cv2.getPerspectiveTransform(quad, dst)
    return cv2.warpPerspective(bgr, m, (max_w, max_h))


def copy_exif(src: Path, dest: Path) -> None:
    try:
        import piexif
        from PIL import Image

        exif_bytes = None
        try:
            exif_dict = piexif.load(str(src))
            # strip thumbnail if huge
            exif_dict.pop("thumbnail", None)
            exif_bytes = piexif.dump(exif_dict)
        except Exception:
            with Image.open(src) as im:
                raw = im.info.get("exif")
                if raw:
                    exif_bytes = raw
        if not exif_bytes:
            return
        with Image.open(dest) as im:
            im.save(dest, exif=exif_bytes, quality=92)
    except Exception:
        pass


def save_jpeg(path: Path, bgr: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    if not ok:
        raise RuntimeError(f"JPEG encode failed: {path}")
    buf.tofile(str(path))


def still_candidates(work: dict, root: Path) -> list[tuple[dict, Path]]:
    out = []
    for m in (work.get("members") or {}).get("stills") or []:
        role = (m.get("role") or "still").lower()
        if role in {"frontal", "sheet"}:
            continue
        rel = m.get("path")
        if not rel:
            continue
        p = resolve_member(root, rel)
        if p and p.suffix.lower() in IMAGE_EXTS | {".heic", ".heif"}:
            out.append((m, p))
    return out


def process_work(work: dict, root: Path, ready: Path, *, dry_run: bool, force: bool) -> str:
    wid = work.get("work_id") or ""
    pres = work.setdefault(
        "presentation",
        {
            "frontal_asset_id": None,
            "status": "unavailable",
            "confidence": None,
            "source": None,
            "needs_review": True,
            "notes": "",
        },
    )
    # Manuell gesetzt nicht überschreiben
    if not force and pres.get("source") == "manual" and pres.get("frontal_asset_id"):
        return "skip-manual"

    cands = still_candidates(work, root)
    if not cands:
        pres.update(
            {
                "frontal_asset_id": None,
                "status": "unavailable",
                "confidence": 0.0,
                "source": "auto",
                "needs_review": True,
                "notes": "keine Still-Dateien",
            }
        )
        return "no-still"

    best = None  # (score, member, path, warped)
    for member, path in cands:
        bgr = load_bgr(path)
        if bgr is None:
            continue
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        quad, score = find_best_quad(gray)
        if quad is None:
            continue
        warped = warp_frontal(bgr, quad)
        if best is None or score > best[0]:
            best = (score, member, path, warped)

    aid = f"{wid}__frontal"
    dest = ready / f"{aid}.jpg"
    rel = f"work/ready/{aid}.jpg"

    if best is None or best[0] < 0.22:
        # Fallback: größtes Still als „best effort“, aber needs_review
        member, path = max(cands, key=lambda t: t[1].stat().st_size)
        bgr = load_bgr(path)
        if bgr is None:
            pres.update(
                {
                    "frontal_asset_id": None,
                    "status": "unavailable",
                    "confidence": 0.0,
                    "source": "auto",
                    "needs_review": True,
                    "notes": "Bild nicht lesbar / kein Quad",
                }
            )
            return "unavailable"
        if not dry_run:
            save_jpeg(dest, bgr)
            copy_exif(path, dest)
        # Member-Eintrag
        stills = (work.setdefault("members", {})).setdefault("stills", [])
        stills = [m for m in stills if (m.get("role") or "") != "frontal" and m.get("asset_id") != aid]
        stills.append(
            {
                "asset_id": aid,
                "path": rel,
                "legacy_name": path.name,
                "role": "frontal",
                "variant_index": 0,
                "derived_from": member.get("asset_id"),
            }
        )
        work["members"]["stills"] = stills
        pres.update(
            {
                "frontal_asset_id": aid,
                "status": "needs_review",
                "confidence": float(best[0]) if best else 0.1,
                "source": "auto",
                "needs_review": True,
                "notes": "kein sicheres Rechteck — Kopie des besten Stills",
            }
        )
        return "needs_review"

    score, member, path, warped = best
    if not dry_run:
        save_jpeg(dest, warped)
        copy_exif(path, dest)

    stills = (work.setdefault("members", {})).setdefault("stills", [])
    stills = [m for m in stills if (m.get("role") or "") != "frontal" and m.get("asset_id") != aid]
    stills.append(
        {
            "asset_id": aid,
            "path": rel,
            "legacy_name": path.name,
            "role": "frontal",
            "variant_index": 0,
            "derived_from": member.get("asset_id"),
        }
    )
    work["members"]["stills"] = stills

    ok = score >= 0.35
    pres.update(
        {
            "frontal_asset_id": aid,
            "status": "ok" if ok else "needs_review",
            "confidence": round(float(score), 3),
            "source": "auto",
            "needs_review": not ok,
            "notes": f"warp aus {member.get('asset_id')}",
        }
    )
    return "ok" if ok else "needs_review"


def main() -> None:
    p = argparse.ArgumentParser(description="Frontalbilder ableiten und presentation taggen")
    p.add_argument("--config", type=Path, default=None)
    p.add_argument("--catalog", type=Path, default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--force", action="store_true", help="Auch manuelle Frontals überschreiben")
    p.add_argument("--limit", type=int, default=0)
    args = p.parse_args()

    cfg = load_pipeline_config(args.config)
    root = data_root(cfg)
    catalog_path = args.catalog or (root / "catalog.json")
    if not catalog_path.is_file():
        die(f"catalog.json fehlt: {catalog_path}")
    ready = root / "work" / "ready"
    ready.mkdir(parents=True, exist_ok=True)

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    works = catalog.get("works") or []
    print(f"Frontal extract {uuid.uuid4().hex[:8]}")
    print(f"  catalog: {catalog_path}")
    print(f"  ready:   {ready}")

    counts = {"ok": 0, "needs_review": 0, "unavailable": 0, "no-still": 0, "skip-manual": 0}
    n = 0
    for work in works:
        # Video-only / reine Sheets ohne Still: skip gracefully
        status = process_work(work, root, ready, dry_run=args.dry_run, force=args.force)
        counts[status] = counts.get(status, 0) + 1
        wid = work.get("work_id")
        pres = work.get("presentation") or {}
        print(
            f"  · {wid}: {status}"
            f"  conf={pres.get('confidence')}  frontal={pres.get('frontal_asset_id')}"
        )
        n += 1
        if args.limit and n >= args.limit:
            break

    if not args.dry_run:
        catalog_path.write_text(
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"  geschrieben: {catalog_path}")
    print(f"Fertig: {counts}")


if __name__ == "__main__":
    main()
