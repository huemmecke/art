#!/usr/bin/env python3
"""T005: QR aus Work-Bildern lesen; OK → work/ready, sonst quarantine/."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys
import uuid
from pathlib import Path

from paths import data_root, ensure_layout, load_pipeline_config

try:
    from PIL import Image, ImageOps
except ImportError:  # pragma: no cover
    Image = None  # type: ignore
    ImageOps = None  # type: ignore

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
except Exception:  # noqa: BLE001
    pass

try:
    from pyzbar.pyzbar import ZBarSymbol, decode as zbar_decode
except ImportError:  # pragma: no cover
    zbar_decode = None  # type: ignore
    ZBarSymbol = None  # type: ignore


SAFE_ID_RE = re.compile(r"[^A-Za-z0-9._-]+")


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def unique_dest(dest: Path) -> Path:
    if not dest.exists():
        return dest
    stem, suffix = dest.stem, dest.suffix
    parent = dest.parent
    n = 2
    while True:
        candidate = parent / f"{stem}__{n}{suffix}"
        if not candidate.exists():
            return candidate
        n += 1


def sanitize_asset_id(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        return ""
    # URL → letzter Pfadteil
    if "://" in text or text.startswith("www."):
        text = text.rstrip("/").split("/")[-1]
        if "?" in text:
            text = text.split("?", 1)[0]
    text = text.strip().replace(" ", "-")
    text = SAFE_ID_RE.sub("-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-._")
    return text[:120]


def open_image(path: Path):
    if Image is None:
        raise RuntimeError("Pillow fehlt")
    img = Image.open(path)
    img = ImageOps.exif_transpose(img)
    return img.convert("RGB")


def decode_qr_values(path: Path) -> list[str]:
    if zbar_decode is None:
        raise RuntimeError("pyzbar fehlt")
    img = open_image(path)
    found: list[str] = []
    variants = [img]
    # Mehrere Skalen/Kontraste für schräg fotografierte Codes
    w, h = img.size
    for scale in (0.5, 1.5, 2.0):
        nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
        if (nw, nh) != (w, h):
            variants.append(img.resize((nw, nh)))
    gray = ImageOps.grayscale(img)
    variants.append(gray)
    variants.append(ImageOps.autocontrast(gray))

    seen: set[str] = set()
    for variant in variants:
        for hit in zbar_decode(variant, symbols=[ZBarSymbol.QRCODE]):
            raw = hit.data.decode("utf-8", errors="replace").strip()
            if raw and raw not in seen:
                seen.add(raw)
                found.append(raw)
        if found:
            break
    return found


def classify_qr(raw_values: list[str]) -> tuple[str, str | None, list[str]]:
    """Returns status, asset_id|None, flags."""
    if not raw_values:
        return "qr_missing", None, ["qr_missing"]
    ids = []
    for raw in raw_values:
        aid = sanitize_asset_id(raw)
        if aid:
            ids.append((raw, aid))
    if not ids:
        return "qr_invalid", None, ["qr_invalid"]
    unique_aids = {a for _, a in ids}
    if len(unique_aids) > 1:
        return "qr_ambiguous", None, ["qr_ambiguous"]
    raw, aid = ids[0]
    return "ok", aid, []


def iter_work_images(work: Path, image_exts: set[str]) -> list[Path]:
    skip_dirs = {"ready"}
    files: list[Path] = []
    for p in sorted(work.rglob("*")):
        if not p.is_file() or p.name.startswith("."):
            continue
        if any(part in skip_dirs for part in p.relative_to(work).parts[:-1]):
            continue
        if p.suffix.lower().lstrip(".") in image_exts:
            files.append(p)
    return files


def write_manifest(manifests: Path, run_id: str, meta: dict, rows: list[dict]) -> Path:
    manifests.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = manifests / f"qr_{stamp}_{run_id[:8]}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        f.write(json.dumps({"type": "run", **meta}, ensure_ascii=False) + "\n")
        for row in rows:
            f.write(json.dumps({"type": "asset", **row}, ensure_ascii=False) + "\n")
    return path


def write_draft_sidecar(sidecars: Path, asset_id: str, source: Path, qr_raw: str) -> Path:
    sidecars.mkdir(parents=True, exist_ok=True)
    path = sidecars / f"{asset_id}.json"
    payload = {
        "schema": "huemmecke.catalog.sidecar/v0",
        "asset_id": asset_id,
        "media_type": "image",
        "source": {
            "original_path": str(source),
            "captured_at": None,
            "ingested_at": None,
        },
        "identity": {"qr_raw": qr_raw, "qr_ok": True},
        "creation_year": {
            "value": None,
            "source": None,
            "confidence": None,
            "needs_review": True,
        },
        "orientation": {"applied_degrees": 0, "exif_orientation": None},
        "catalog": {
            "title": None,
            "description": "",
            "keywords": [],
            "series": None,
            "language": "de",
        },
        "derivatives": {
            "master": None,
            "highres": None,
            "web": None,
            "thumb": None,
        },
        "models": {"vision": None, "ocr": None, "processed_at": None},
        "review": {"flags": [], "notes": "draft after QR"},
    }
    if path.exists():
        # bestehende Sidecar nicht überschreiben — Merge minimal
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
            old["identity"] = payload["identity"]
            old["asset_id"] = asset_id
            payload = old
        except Exception:  # noqa: BLE001
            pass
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def process_one(
    src: Path,
    *,
    ready: Path,
    quarantine: Path,
    sidecars: Path,
    dry_run: bool,
) -> dict:
    row = {
        "source": str(src),
        "source_name": src.name,
        "qr_raw": [],
        "asset_id": None,
        "status": None,
        "flags": [],
        "dest": None,
        "sidecar": None,
        "error": None,
    }
    try:
        raw_values = decode_qr_values(src)
        row["qr_raw"] = raw_values
        status, asset_id, flags = classify_qr(raw_values)
        row["status"] = status
        row["flags"] = flags
        row["asset_id"] = asset_id

        if status == "ok" and asset_id:
            dest = unique_dest(ready / f"{asset_id}{src.suffix.lower()}")
            row["dest"] = str(dest)
            if not dry_run:
                ready.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dest))
                sc = write_draft_sidecar(sidecars, asset_id, dest, raw_values[0])
                row["sidecar"] = str(sc)
            return row

        # Quarantäne
        reason = status or "qr_missing"
        qdir = quarantine / reason
        dest = unique_dest(qdir / src.name)
        row["dest"] = str(dest)
        if not dry_run:
            qdir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))
            note = qdir / f"{dest.stem}.qr.json"
            note.write_text(
                json.dumps(
                    {
                        "source_name": src.name,
                        "status": reason,
                        "qr_raw": raw_values,
                        "flags": flags,
                        "moved_at": dt.datetime.now().isoformat(timespec="seconds"),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
        return row
    except Exception as e:  # noqa: BLE001
        row["status"] = "error"
        row["flags"] = ["error"]
        row["error"] = str(e)
        dest = unique_dest(quarantine / "error" / src.name)
        row["dest"] = str(dest)
        if not dry_run:
            (quarantine / "error").mkdir(parents=True, exist_ok=True)
            if src.exists():
                shutil.move(str(src), str(dest))
        return row


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="QR-Scan work → ready|quarantine")
    p.add_argument("--data-root", help="Override data root")
    p.add_argument("--work", help="Work-Ordner")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--config", type=Path)
    p.add_argument("--limit", type=int, default=0, help="Max. Dateien (0=alle)")
    return p


def main() -> None:
    args = build_parser().parse_args()
    if Image is None or zbar_decode is None:
        die("Pillow und pyzbar müssen installiert sein (catalog/.venv).")

    config = load_pipeline_config(args.config)
    ingest_cfg = config.get("ingest") or {}
    image_exts = {e.lower() for e in ingest_cfg.get("image_exts", [])}

    root = (
        Path(os.path.expanduser(args.data_root)).resolve()
        if args.data_root
        else data_root(config)
    )
    layout = ensure_layout(root)
    work = Path(args.work).expanduser().resolve() if args.work else layout["work"]
    ready = work / "ready"
    quarantine = layout["quarantine"]
    sidecars = layout["sidecars"]

    files = iter_work_images(work, image_exts)
    if args.limit and args.limit > 0:
        files = files[: args.limit]

    run_id = str(uuid.uuid4())
    started = dt.datetime.now().isoformat(timespec="seconds")
    print(f"QR run {run_id[:8]}")
    print(f"  work:       {work}")
    print(f"  ready:      {ready}")
    print(f"  quarantine: {quarantine}")
    print(f"  files: {len(files)}{'  DRY-RUN' if args.dry_run else ''}")

    rows: list[dict] = []
    counts: dict[str, int] = {}
    for src in files:
        row = process_one(
            src,
            ready=ready,
            quarantine=quarantine,
            sidecars=sidecars,
            dry_run=args.dry_run,
        )
        rows.append(row)
        st = row.get("status") or "unknown"
        counts[st] = counts.get(st, 0) + 1
        mark = "✓" if st == "ok" else ("·" if args.dry_run else "✗")
        print(
            f"  {mark} {row.get('source_name')} → {st}"
            f" id={row.get('asset_id') or '-'} dest={row.get('dest')}"
        )

    meta = {
        "run_id": run_id,
        "started_at": started,
        "finished_at": dt.datetime.now().isoformat(timespec="seconds"),
        "work": str(work),
        "ready": str(ready),
        "quarantine": str(quarantine),
        "dry_run": args.dry_run,
        "counts": counts,
        "total": len(rows),
    }
    if args.dry_run:
        print("\nDRY-RUN: kein Manifest / keine Moves")
    else:
        manifest = write_manifest(layout["manifests"], run_id, meta, rows)
        print(f"\nManifest: {manifest}")

    ok_n = counts.get("ok", 0)
    print(f"Fertig: {ok_n} ok / {len(rows)} total → {counts}")
    # Nicht-ok ist erwartbar (fehlende QR) — Exit 0, außer harte Fehler
    if counts.get("error", 0):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
