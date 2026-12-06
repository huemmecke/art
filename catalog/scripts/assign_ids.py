#!/usr/bin/env python3
"""IDs ohne QR: Gruppierung zusammengehöriger Aufnahmen + ready/ + Sidecars."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys
import uuid
from collections import defaultdict
from pathlib import Path

from paths import data_root, ensure_layout, load_pipeline_config

SAFE_ID_RE = re.compile(r"[^A-Za-z0-9._-]+")
# Nur echte Varianten-Suffixe, nicht IMG_0600 selbst:
#   IMG_0614 (2)  |  IMG_0614__2  |  IMG_0614__v2
VARIANT_RE = re.compile(
    r"^(?P<base>.+?)(?:\s*\((?P<paren>\d+)\)|__(?P<suf>v?\d+))$",
    re.IGNORECASE,
)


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


def sanitize(text: str) -> str:
    text = text.strip().replace(" ", "-")
    text = SAFE_ID_RE.sub("-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-._")
    return text[:120]


def parse_group(path: Path) -> tuple[str, int, str]:
    """Return (group_id, variant_index, asset_id). variant 0 = primary."""
    stem = path.stem.strip()
    base = stem
    variant = 0
    m = VARIANT_RE.match(stem)
    if m:
        base = m.group("base").strip()
        raw = m.group("paren") or m.group("suf") or "0"
        raw = raw.lstrip("vV")
        try:
            variant = int(raw)
        except ValueError:
            variant = 0
        # "IMG_0614-2" where 2 is not a variant but part of id? Heuristic:
        # only treat as variant if base looks like camera roll / ends with digits
        # and suffix is small. Keep simple: always strip trailing (n)/-n/__n.
    group_id = sanitize(base) or f"group-{uuid.uuid4().hex[:8]}"
    if variant <= 0:
        asset_id = group_id
        variant = 0
    else:
        asset_id = f"{group_id}__v{variant}"
    return group_id, variant, asset_id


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


def write_draft_sidecar(
    sidecars: Path,
    *,
    asset_id: str,
    group_id: str,
    variant: int,
    role: str,
    dest: Path,
    members: list[str],
) -> Path:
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
        "group": {
            "group_id": group_id,
            "role": role,  # primary | variant
            "variant_index": variant,
            "members": members,
        },
        "work_id": group_id,
        "creation_year": {
            "value": None,
            "source": None,
            "confidence": None,
            "needs_review": True,
        },
        "technique": {
            "value": None,
            "source": None,
            "needs_review": True,
        },
        "orientation": {"applied_degrees": 0, "exif_orientation": None},
        "catalog": {
            "title": None,
            "description": "",
            "keywords": [],
            "work_group": None,
            "series": group_id,
            "language": "de",
        },
        "derivatives": {
            "master": None,
            "highres": None,
            "web": None,
            "thumb": None,
            "framed": None,
        },
        "models": {"vision": None, "ocr": None, "processed_at": None},
        "review": {
            "flags": [
                "id_from_filename",
                "grouped_by_filename",
                "year_needs_review",
                "technique_needs_review",
            ],
            "notes": "ID/Gruppe aus Dateiname; Jahr/Technik im Sidecar nachpflegen",
        },
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def write_group_index(sidecars: Path, group_id: str, members: list[dict]) -> Path:
    gdir = sidecars / "groups"
    gdir.mkdir(parents=True, exist_ok=True)
    path = gdir / f"{group_id}.json"
    payload = {
        "schema": "huemmecke.catalog.group/v0",
        "group_id": group_id,
        "member_count": len(members),
        "primary_asset_id": next(
            (m["asset_id"] for m in members if m.get("role") == "primary"),
            members[0]["asset_id"] if members else None,
        ),
        "members": members,
        "updated_at": dt.datetime.now().isoformat(timespec="seconds"),
    }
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
    p = argparse.ArgumentParser(description="IDs + Gruppen aus Dateinamen (ohne QR)")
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

    # Erst gruppieren, dann Rollen vergeben
    buckets: dict[str, list[tuple[Path, int, str]]] = defaultdict(list)
    for src in files:
        group_id, variant, asset_id = parse_group(src)
        buckets[group_id].append((src, variant, asset_id))

    run_id = str(uuid.uuid4())
    started = dt.datetime.now().isoformat(timespec="seconds")
    print(f"Assign-IDs run {run_id[:8]} (filename groups, no QR)")
    print(f"  work:  {work}")
    print(f"  ready: {ready}")
    print(f"  files: {len(files)} in {len(buckets)} Gruppen"
          f"{'  DRY-RUN' if args.dry_run else ''}")

    rows: list[dict] = []
    for group_id, items in sorted(buckets.items()):
        # Primary: variant 0 bevorzugen, sonst kleinster Index, sonst erste Datei
        items_sorted = sorted(items, key=lambda t: (t[1] if t[1] > 0 else 0, t[0].name))
        primary_src = None
        for src, variant, asset_id in items_sorted:
            if variant == 0:
                primary_src = src
                break
        if primary_src is None:
            primary_src = items_sorted[0][0]

        # Asset-IDs finalisieren (eine primary ohne __v, Rest __vN)
        finalized: list[tuple[Path, int, str, str]] = []
        used_variants: set[int] = set()
        auto_v = 1
        for src, variant, _ in items_sorted:
            if src == primary_src:
                role = "primary"
                asset_id = group_id
                v_idx = 0
            else:
                role = "variant"
                v_idx = variant if variant > 0 and variant not in used_variants else auto_v
                while v_idx in used_variants or v_idx == 0:
                    v_idx = auto_v
                    auto_v += 1
                used_variants.add(v_idx)
                auto_v = max(auto_v, v_idx + 1)
                asset_id = f"{group_id}__v{v_idx}"
            finalized.append((src, v_idx, asset_id, role))

        member_ids = [a for _, _, a, _ in finalized]
        group_members_meta: list[dict] = []

        for src, v_idx, asset_id, role in finalized:
            group_dir = ready / group_id
            dest_name = f"{asset_id}{src.suffix.lower()}"
            dest = unique_dest(group_dir / dest_name)
            row = {
                "source": str(src),
                "source_name": src.name,
                "asset_id": asset_id,
                "group_id": group_id,
                "role": role,
                "variant_index": v_idx,
                "dest": str(dest),
                "status": "ok",
                "id_source": "filename",
                "sidecar": None,
            }
            if not args.dry_run:
                group_dir.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dest))
                sc = write_draft_sidecar(
                    sidecars,
                    asset_id=asset_id,
                    group_id=group_id,
                    variant=v_idx,
                    role=role,
                    dest=dest,
                    members=member_ids,
                )
                row["sidecar"] = str(sc)
            group_members_meta.append(
                {
                    "asset_id": asset_id,
                    "role": role,
                    "variant_index": v_idx,
                    "path": str(dest),
                    "source_name": src.name,
                }
            )
            rows.append(row)
            mark = "★" if role == "primary" else "·"
            print(f"  {mark} [{group_id}] {src.name} → {role} {asset_id}")

        if not args.dry_run:
            write_group_index(sidecars, group_id, group_members_meta)

    meta = {
        "run_id": run_id,
        "started_at": started,
        "finished_at": dt.datetime.now().isoformat(timespec="seconds"),
        "mode": "filename_groups",
        "dry_run": args.dry_run,
        "total": len(rows),
        "groups": len(buckets),
        "work": str(work),
        "ready": str(ready),
    }
    if args.dry_run:
        print("\nDRY-RUN: keine Moves")
    else:
        manifest = write_manifest(layout["manifests"], run_id, meta, rows)
        print(f"\nManifest: {manifest}")
    multi = sum(1 for g, items in buckets.items() if len(items) > 1)
    print(f"Fertig: {len(rows)} Assets in {len(buckets)} Gruppen "
          f"({multi} mit mehreren Aufnahmen)")


if __name__ == "__main__":
    main()
