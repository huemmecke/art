#!/usr/bin/env python3
"""IDs ohne QR: Work-Bilder per Dateiname nach work/ready/ + Draft-Sidecar."""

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


def id_from_filename(path: Path) -> str:
    stem = path.stem
    # "IMG_0614 (2)" → IMG_0614-2
    stem = stem.replace("(", "").replace(")", "")
    stem = stem.strip().replace(" ", "-")
    stem = SAFE_ID_RE.sub("-", stem)
    stem = re.sub(r"-{2,}", "-", stem).strip("-._")
    return stem[:120] or f"asset-{uuid.uuid4().hex[:8]}"


def iter_work_images(work: Path, image_exts: set[str]) -> list[Path]:
    files: list[Path] = []
    for p in sorted(work.rglob("*")):
        if not p.is_file() or p.name.startswith("."):
            continue
        rel_parts = p.relative_to(work).parts
        if "ready" in rel_parts[:-1]:
            continue
        if p.suffix.lower().lstrip(".") in image_exts:
            files.append(p)
    return files


def write_draft_sidecar(sidecars: Path, asset_id: str, dest: Path) -> Path:
    path = sidecars / f"{asset_id}.json"
    payload = {
        "schema": "huemmecke.catalog.sidecar/v0",
        "asset_id": asset_id,
        "media_type": "image",
        "source": {
            "original_path": str(dest),
            "captured_at": None,
            "ingested_at": dt.datetime.now().isoformat(timespec="seconds"),
        },
        "identity": {
            "qr_raw": None,
            "qr_ok": False,
            "id_source": "filename",
        },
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
        "review": {
            "flags": ["id_from_filename"],
            "notes": "ID aus Dateiname; QR später optional",
        },
    }
    if path.exists():
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
            old["identity"] = payload["identity"]
            old["asset_id"] = asset_id
            old["source"]["original_path"] = str(dest)
            payload = old
        except Exception:  # noqa: BLE001
            pass
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def write_manifest(manifests: Path, run_id: str, meta: dict, rows: list[dict]) -> Path:
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = manifests / f"assign_{stamp}_{run_id[:8]}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        f.write(json.dumps({"type": "run", **meta}, ensure_ascii=False) + "\n")
        for row in rows:
            f.write(json.dumps({"type": "asset", **row}, ensure_ascii=False) + "\n")
    return path


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="IDs aus Dateinamen (ohne QR)")
    p.add_argument("--data-root")
    p.add_argument("--work")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--config", type=Path)
    p.add_argument("--limit", type=int, default=0)
    return p


def main() -> None:
    args = build_parser().parse_args()
    config = load_pipeline_config(args.config)
    image_exts = {e.lower() for e in (config.get("ingest") or {}).get("image_exts", [])}

    root = (
        Path(os.path.expanduser(args.data_root)).resolve()
        if args.data_root
        else data_root(config)
    )
    layout = ensure_layout(root)
    work = Path(args.work).expanduser().resolve() if args.work else layout["work"]
    ready = work / "ready"
    sidecars = layout["sidecars"]

    files = iter_work_images(work, image_exts)
    if args.limit and args.limit > 0:
        files = files[: args.limit]

    run_id = str(uuid.uuid4())
    started = dt.datetime.now().isoformat(timespec="seconds")
    print(f"Assign-IDs run {run_id[:8]} (from filename, no QR)")
    print(f"  work:  {work}")
    print(f"  ready: {ready}")
    print(f"  files: {len(files)}{'  DRY-RUN' if args.dry_run else ''}")

    rows: list[dict] = []
    for src in files:
        asset_id = id_from_filename(src)
        dest = unique_dest(ready / f"{asset_id}{src.suffix.lower()}")
        row = {
            "source": str(src),
            "source_name": src.name,
            "asset_id": asset_id,
            "dest": str(dest),
            "status": "ok",
            "id_source": "filename",
            "sidecar": None,
        }
        if not args.dry_run:
            ready.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))
            sc = write_draft_sidecar(sidecars, asset_id, dest)
            row["sidecar"] = str(sc)
        rows.append(row)
        print(f"  ✓ {src.name} → {asset_id} → {dest.name}")

    meta = {
        "run_id": run_id,
        "started_at": started,
        "finished_at": dt.datetime.now().isoformat(timespec="seconds"),
        "mode": "filename",
        "dry_run": args.dry_run,
        "total": len(rows),
        "work": str(work),
        "ready": str(ready),
    }
    if args.dry_run:
        print("\nDRY-RUN: keine Moves")
    else:
        manifest = write_manifest(layout["manifests"], run_id, meta, rows)
        print(f"\nManifest: {manifest}")
    print(f"Fertig: {len(rows)} IDs aus Dateinamen")


if __name__ == "__main__":
    main()
