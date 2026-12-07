#!/usr/bin/env python3
"""Frontalansicht: nur nahezu frontale Stills → Perspektiv-Entzerrung → Freistellen.

Regel (bewusst streng):
  - Schrägaufnahmen werden NICHT zum „Frontal“ gemacht.
  - Quelle muss schon weitgehend von vorne sein (geringe Trapez-Verzerrung).
  - Dann: exakte Rechteck-Homographie + Hintergrund entfernen (PNG mit Alpha).
  - Sonst: presentation.status = unavailable (kein Fake-Frontal).

Ausgabe: work/ready/{work_id}__frontal.png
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

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".heic", ".heif"}

# Schwellen: Skew 0 = Rechteck in der Bildebene, 1 = stark perspektivisch
DEFAULT_MAX_SKEW = 0.14          # darüber: nicht frontal genug als Quelle
DEFAULT_MIN_COVER = 0.10         # Mindestanteil Papierfläche am Bild
DEFAULT_MIN_RECT_FILL = 0.82     # Quad vs. minAreaRect


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def resolve_member(root: Path, rel: str) -> Path | None:
    p = Path(rel)
    if not p.is_absolute():
        p = root / p
    return p if p.is_file() else None


def load_bgr(path: Path, max_side: int = 2800) -> np.ndarray | None:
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


def perspective_skew(quad: np.ndarray) -> float:
    """0 ≈ frontal (Parallelogramm/Rechteck), höher = Schrägsicht."""
    tl, tr, br, bl = quad
    top = float(np.linalg.norm(tr - tl))
    bot = float(np.linalg.norm(br - bl))
    left = float(np.linalg.norm(bl - tl))
    right = float(np.linalg.norm(br - tr))
    h_ratio = abs(top - bot) / max(top, bot, 1e-6)
    v_ratio = abs(left - right) / max(left, right, 1e-6)
    # Winkelabweichung von 90° an den Ecken
    def corner_dev(a, b, c) -> float:
        v1 = a - b
        v2 = c - b
        n1 = np.linalg.norm(v1)
        n2 = np.linalg.norm(v2)
        if n1 < 1e-6 or n2 < 1e-6:
            return 1.0
        cos = float(np.clip(np.dot(v1, v2) / (n1 * n2), -1.0, 1.0))
        ang = abs(np.degrees(np.arccos(cos)) - 90.0)
        return ang / 90.0

    ang = max(
        corner_dev(tl, tr, br),
        corner_dev(tr, br, bl),
        corner_dev(br, bl, tl),
        corner_dev(bl, tl, tr),
    )
    return float(max(h_ratio, v_ratio, ang * 0.5))


def quad_metrics(approx: np.ndarray, img_area: float) -> dict | None:
    if len(approx) != 4:
        return None
    area = abs(cv2.contourArea(approx))
    if area < img_area * 0.05:
        return None
    rect = cv2.minAreaRect(approx)
    rw, rh = rect[1]
    if rw < 1 or rh < 1:
        return None
    fill = float(area / (rw * rh))
    cover = float(area / img_area)
    aspect = max(rw, rh) / max(min(rw, rh), 1e-6)
    if aspect > 4.0:
        return None
    quad = order_quad(approx)
    skew = perspective_skew(quad)
    return {
        "quad": quad,
        "cover": cover,
        "fill": fill,
        "skew": skew,
        "score": cover * 0.35 + fill * 0.35 + (1.0 - min(skew, 1.0)) * 0.30,
    }


def find_paper_quad(gray: np.ndarray) -> dict | None:
    img_area = float(gray.shape[0] * gray.shape[1])
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    best: dict | None = None
    for method in ("canny", "adaptive"):
        if method == "canny":
            edges = cv2.Canny(blur, 40, 140)
            edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)
        else:
            edges = cv2.adaptiveThreshold(
                blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 7
            )
        contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        contours = sorted(contours, key=cv2.contourArea, reverse=True)[:50]
        for cnt in contours:
            peri = cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)
            m = quad_metrics(approx, img_area)
            if m is None:
                continue
            if best is None or m["score"] > best["score"]:
                best = m
    return best


def warp_to_rectangle(bgr: np.ndarray, quad: np.ndarray) -> np.ndarray:
    tl, tr, br, bl = quad
    width = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
    height = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
    width = max(width, 64)
    height = max(height, 64)
    dst = np.array(
        [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]],
        dtype=np.float32,
    )
    matrix = cv2.getPerspectiveTransform(quad, dst)
    return cv2.warpPerspective(bgr, matrix, (width, height), flags=cv2.INTER_LANCZOS4)


def freistellen(bgr: np.ndarray) -> np.ndarray:
    """Hintergrund per Flood-Fill von den Ecken entfernen → BGRA."""
    h, w = bgr.shape[:2]
    work = bgr.copy()
    mask = np.zeros((h + 2, w + 2), np.uint8)
    # Toleranz für Tisch/Schatten
    lo, up = (18, 18, 18), (18, 18, 18)
    for seed in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (0, h // 2)):
        try:
            cv2.floodFill(
                work,
                mask,
                seed,
                (0, 0, 0),
                lo,
                up,
                flags=cv2.FLOODFILL_MASK_ONLY | (255 << 8),
            )
        except cv2.error:
            continue
    bg = mask[1:-1, 1:-1]
    fg = np.where(bg == 0, 255, 0).astype(np.uint8)
    kernel = np.ones((5, 5), np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, kernel, iterations=2)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, kernel, iterations=1)
    # zu wenig Vordergrund → ganzes Bild als opak behalten (nach Warp meist OK)
    if float(np.count_nonzero(fg)) < 0.15 * h * w:
        fg = np.full((h, w), 255, np.uint8)
    rgba = cv2.cvtColor(bgr, cv2.COLOR_BGR2BGRA)
    rgba[:, :, 3] = fg
    ys, xs = np.where(fg > 0)
    if len(xs) == 0:
        return rgba
    pad = 4
    x0, x1 = max(int(xs.min()) - pad, 0), min(int(xs.max()) + pad + 1, w)
    y0, y1 = max(int(ys.min()) - pad, 0), min(int(ys.max()) + pad + 1, h)
    return rgba[y0:y1, x0:x1]


def copy_exif(src: Path, dest: Path) -> None:
    """EXIF best-effort; PNG unterstützt nur begrenzte EXIF-Einbettung via piexif."""
    try:
        import piexif
        from PIL import Image

        try:
            exif_dict = piexif.load(str(src))
            exif_dict.pop("thumbnail", None)
            exif_bytes = piexif.dump(exif_dict)
        except Exception:
            with Image.open(src) as im:
                exif_bytes = im.info.get("exif")
        if not exif_bytes:
            return
        with Image.open(dest) as im:
            if dest.suffix.lower() in {".jpg", ".jpeg"}:
                im.save(dest, exif=exif_bytes, quality=92)
            else:
                # PNG: als info speichern, wo möglich
                im.save(dest, pnginfo=None)
                # piexif kann in PNG schreiben
                try:
                    piexif.insert(exif_bytes, str(dest))
                except Exception:
                    pass
    except Exception:
        pass


def save_png(path: Path, bgra: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(".png", bgra)
    if not ok:
        raise RuntimeError(f"PNG encode failed: {path}")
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
        if p and p.suffix.lower() in IMAGE_EXTS:
            out.append((m, p))
    return out


def set_unavailable(pres: dict, note: str) -> None:
    pres.update(
        {
            "frontal_asset_id": None,
            "status": "unavailable",
            "confidence": 0.0,
            "source": "auto",
            "needs_review": True,
            "notes": note,
        }
    )


def process_work(
    work: dict,
    root: Path,
    ready: Path,
    *,
    dry_run: bool,
    force: bool,
    max_skew: float,
    min_cover: float,
    min_fill: float,
) -> str:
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
    if not force and pres.get("source") == "manual" and pres.get("frontal_asset_id"):
        return "skip-manual"

    cands = still_candidates(work, root)
    if not cands:
        set_unavailable(pres, "keine Still-Dateien")
        return "no-still"

    # Nur Quellen mit geringer Perspektiv-Schräge
    eligible: list[tuple[float, dict, Path, np.ndarray, dict]] = []
    rejected_skew = 0
    for member, path in cands:
        bgr = load_bgr(path)
        if bgr is None:
            continue
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        meta = find_paper_quad(gray)
        if meta is None:
            continue
        if meta["cover"] < min_cover or meta["fill"] < min_fill:
            continue
        if meta["skew"] > max_skew:
            rejected_skew += 1
            continue
        eligible.append((meta["score"], member, path, bgr, meta))

    if not eligible:
        note = (
            f"kein nahezu frontales Still (abgelehnt wegen Schrägsicht: {rejected_skew})"
            if rejected_skew
            else "kein Papier-Rechteck / nicht frontal genug"
        )
        set_unavailable(pres, note)
        # Alte Auto-Frontals entfernen-Hinweis in members belassen, aber Tag clear
        return "unavailable"

    eligible.sort(key=lambda t: t[0], reverse=True)
    _score, member, path, bgr, meta = eligible[0]
    warped = warp_to_rectangle(bgr, meta["quad"])
    cutout = freistellen(warped)

    aid = f"{wid}__frontal"
    dest = ready / f"{aid}.png"
    rel = f"work/ready/{aid}.png"

    if not dry_run:
        # alte jpg-Frontals aufräumen
        legacy = ready / f"{aid}.jpg"
        if legacy.exists():
            legacy.unlink()
        save_png(dest, cutout)
        copy_exif(path, dest)

    stills = (work.setdefault("members", {})).setdefault("stills", [])
    stills = [
        m
        for m in stills
        if (m.get("role") or "") != "frontal" and m.get("asset_id") != aid
    ]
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

    # Confidence: Frontality (1-skew) dominant
    conf = float(
        np.clip((1.0 - meta["skew"]) * 0.55 + meta["fill"] * 0.25 + meta["cover"] * 0.20, 0, 1)
    )
    ok = conf >= 0.72 and meta["skew"] <= max_skew * 0.85
    pres.update(
        {
            "frontal_asset_id": aid,
            "status": "ok" if ok else "needs_review",
            "confidence": round(conf, 3),
            "source": "auto",
            "needs_review": not ok,
            "notes": (
                f"entzerrt+freigestellt aus {member.get('asset_id')} "
                f"(skew={meta['skew']:.3f})"
            ),
            "metrics": {
                "skew": round(float(meta["skew"]), 4),
                "cover": round(float(meta["cover"]), 4),
                "fill": round(float(meta["fill"]), 4),
            },
        }
    )
    return "ok" if ok else "needs_review"


def main() -> None:
    p = argparse.ArgumentParser(
        description="Nur nahezu frontale Stills → Entzerrung + Freistellen"
    )
    p.add_argument("--config", type=Path, default=None)
    p.add_argument("--catalog", type=Path, default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--force", action="store_true")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--max-skew", type=float, default=None)
    args = p.parse_args()

    cfg = load_pipeline_config(args.config)
    pres_cfg = cfg.get("presentation") or {}
    max_skew = float(
        args.max_skew
        if args.max_skew is not None
        else pres_cfg.get("max_perspective_skew", DEFAULT_MAX_SKEW)
    )
    min_cover = float(pres_cfg.get("min_quad_cover", DEFAULT_MIN_COVER))
    min_fill = float(pres_cfg.get("min_rect_fill", DEFAULT_MIN_RECT_FILL))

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
    print(f"  max_skew={max_skew} (nur nahezu frontale Quellen)")

    counts = {"ok": 0, "needs_review": 0, "unavailable": 0, "no-still": 0, "skip-manual": 0}
    n = 0
    for work in works:
        status = process_work(
            work,
            root,
            ready,
            dry_run=args.dry_run,
            force=args.force,
            max_skew=max_skew,
            min_cover=min_cover,
            min_fill=min_fill,
        )
        counts[status] = counts.get(status, 0) + 1
        wid = work.get("work_id")
        pr = work.get("presentation") or {}
        print(
            f"  · {wid}: {status}"
            f"  conf={pr.get('confidence')}  frontal={pr.get('frontal_asset_id')}"
            f"  {pr.get('notes','')[:60]}"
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
