#!/usr/bin/env python3
"""Ein Katalog (catalog.json): Werke + Medien gruppieren, Dateien auf unique IDs umbenennen."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import uuid
from collections import defaultdict
from pathlib import Path

from paths import CATALOG_ROOT, data_root, load_pipeline_config
from wv import WorkRef, parse_legacy_path

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".m4v"}


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def path_str(path: Path, root: Path | None) -> str:
    if root is None:
        return str(path.resolve())
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path.resolve())


def iter_media(roots: list[Path]) -> list[Path]:
    files: list[Path] = []
    for root in roots:
        if not root.exists():
            continue
        if root.is_file():
            files.append(root)
            continue
        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.name.startswith("."):
                continue
            parts = set(p.parts)
            if parts & {"sidecars", "manifests", "derivatives", "reports"}:
                continue
            if p.name == "catalog.json":
                continue
            files.append(p)
    return files


def asset_id_for(ref: WorkRef, *, role: str, variant_index: int = 0) -> str:
    if role == "framed":
        return f"{ref.work_id}__framed"
    if role == "video":
        return ref.work_id if ref.work_id.startswith("MH-TL-") else f"{ref.work_id}__video"
    if variant_index > 0:
        return f"{ref.work_id}__v{variant_index}"
    return ref.work_id


def role_for(path: Path, ref: WorkRef) -> str:
    ext = path.suffix.lower()
    if ext in VIDEO_EXTS or ref.work_group == "TL":
        return "video"
    if ref.framed or path.stem.lower().endswith("_framed"):
        return "framed"
    return "still"


def empty_enrichment(year: int | None, year_source: str | None) -> dict:
    return {
        "creation_year": {
            "value": year,
            "source": year_source,
            "confidence": 0.9 if year_source == "filename" else None,
            "needs_review": year is None,
        },
        "technique": {
            "value": None,
            "source": None,
            "needs_review": True,
        },
    }


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_catalog(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def preserve_enrichment(old_works: dict[str, dict], work: dict) -> dict:
    """Behält manuell nachgepflegte Jahr/Technik/Beschreibung."""
    prev = old_works.get(work["work_id"])
    if not prev:
        return work
    for key in ("creation_year", "technique"):
        old = prev.get(key) or {}
        new = work.get(key) or {}
        if old.get("value") is not None and (
            new.get("value") is None or new.get("needs_review")
        ):
            work[key] = old
            if key == "creation_year":
                work.setdefault("enrichment", {})["year_needs_review"] = bool(
                    old.get("needs_review")
                )
            if key == "technique":
                work.setdefault("enrichment", {})["technique_needs_review"] = bool(
                    old.get("needs_review", old.get("value") is None)
                )
    old_cat = prev.get("catalog") or {}
    new_cat = work.setdefault("catalog", {})
    for field in ("description", "keywords", "technique", "title"):
        if old_cat.get(field) in (None, "", []):
            continue
        if new_cat.get(field) in (None, "", []) or field == "technique":
            if field == "technique" and new_cat.get("technique"):
                continue
            if field == "title" and new_cat.get("title") and not prev.get("enrichment", {}).get(
                "title_locked"
            ):
                continue
            if old_cat.get(field):
                new_cat[field] = old_cat[field]
    notes = (prev.get("enrichment") or {}).get("notes")
    if notes and not (work.get("enrichment") or {}).get("notes"):
        work.setdefault("enrichment", {})["notes"] = notes
    return work


def rename_to_unique(
    src: Path, asset_id: str, *, dry_run: bool
) -> tuple[Path, bool]:
    """Rename media file to {asset_id}{ext}. Returns (final_path, renamed?)."""
    dest = src.with_name(f"{asset_id}{src.suffix.lower()}")
    if src.resolve() == dest.resolve():
        return src, False
    if dest.exists():
        die(f"Zielname bereits vergeben: {dest} (von {src.name})")
    if dry_run:
        return dest, True
    # Zwei-Phasen falls nur Groß/Klein geändert würde
    tmp = src.with_name(f".__tmp_{uuid.uuid4().hex[:8]}__{dest.name}")
    src.rename(tmp)
    tmp.rename(dest)
    return dest, True


def catalog_data_available(config: dict) -> Path | None:
    if os.environ.get("CATALOG_DATA_ROOT"):
        return data_root(config)
    root = data_root(config)
    if (root / "work").exists() or (root / "inbox").exists():
        return root
    return None


def default_sources(repo: Path, config: dict) -> list[Path]:
    data = catalog_data_available(config)
    if data is not None:
        for sub in ("work", "inbox"):
            p = data / sub
            if p.exists():
                return [p]
        return [data]
    pilot = config.get("pilot_inbox") or "uploads/huemmecke-art/inbox"
    paths = [repo / pilot]
    uploads = repo / "uploads"
    if uploads.is_dir():
        paths.extend(sorted(uploads.glob("*.mp4")))
        paths.extend(sorted(uploads.glob("*.mov")))
    return paths


def default_out(config: dict) -> Path:
    data = catalog_data_available(config)
    if data is not None:
        return data
    return (CATALOG_ROOT / "fixtures").resolve()


def finalize_bucket(
    items: list[tuple[Path, WorkRef, str]],
) -> list[tuple[Path, WorkRef, str, int, str]]:
    finalized: list[tuple[Path, WorkRef, str, int, str]] = []
    used: set[int] = set()
    auto_v = 1
    primary_picked = False
    items_sorted = sorted(items, key=lambda t: (t[1].variant_index, t[0].name))
    for path, ref, role in items_sorted:
        if role != "still":
            finalized.append(
                (path, ref, role, 0, asset_id_for(ref, role=role))
            )
            continue
        v = ref.variant_index
        if not primary_picked and v == 0:
            primary_picked = True
            v_idx = 0
        elif v > 0 and v not in used:
            v_idx = v
            used.add(v_idx)
        else:
            while auto_v in used or auto_v == 0:
                auto_v += 1
            v_idx = auto_v
            used.add(v_idx)
            auto_v += 1
        aid = asset_id_for(ref, role=role, variant_index=v_idx)
        finalized.append((path, ref, role, v_idx, aid))
    return finalized


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Ein catalog.json: Werke gruppieren, unique Dateinamen, Metadaten nachpflegbar"
    )
    p.add_argument("--source", action="append", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument(
        "--rename",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Dateien auf {asset_id}{ext} umbenennen (default: an)",
    )
    p.add_argument(
        "--split",
        action="store_true",
        help="Zusätzlich einzelne JSON-Dateien schreiben (optional)",
    )
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--config", type=Path)
    return p


def main() -> None:
    args = build_parser().parse_args()
    config = load_pipeline_config(args.config)
    repo = CATALOG_ROOT.parent

    sources = [p.expanduser().resolve() for p in (args.source or default_sources(repo, config))]
    out_root = args.out.expanduser().resolve() if args.out else default_out(config)
    catalog_path = out_root / "catalog.json"
    path_root = out_root if catalog_data_available(config) else repo

    media = []
    seen: set[Path] = set()
    for p in iter_media(sources):
        if p.suffix.lower() not in IMAGE_EXTS | VIDEO_EXTS:
            continue
        if "eva-mats" in str(p):
            continue
        rp = p.resolve()
        if rp in seen:
            continue
        seen.add(rp)
        media.append(rp)

    buckets: dict[str, list[tuple[Path, WorkRef, str]]] = defaultdict(list)
    for path in media:
        ref = parse_legacy_path(path.name)
        buckets[ref.work_id].append((path, ref, role_for(path, ref)))

    run_id = str(uuid.uuid4())
    started = dt.datetime.now().isoformat(timespec="seconds")
    print(f"Catalog run {run_id[:8]}")
    print(f"  sources: {', '.join(str(s) for s in sources)}")
    print(f"  out:     {catalog_path}")
    print(
        f"  media:   {len(media)} → {len(buckets)} Werke"
        f"  rename={'on' if args.rename else 'off'}"
        f"{'  DRY-RUN' if args.dry_run else ''}"
    )

    old = load_catalog(catalog_path)
    old_works = {
        w["work_id"]: w
        for w in (old.get("works") or [])
        if isinstance(w, dict) and w.get("work_id")
    }

    works_out: list[dict] = []
    renamed_n = 0
    asset_n = 0

    for work_id, items in sorted(buckets.items()):
        stills = [t for t in items if t[2] == "still"]
        canonical = (stills or items)[0][1]
        for _p, r, _role in items:
            if r.parse_ok and not r.framed and r.work_group != "MISC":
                canonical = r
                break

        finalized = finalize_bucket(items)
        # collision check across planned names
        planned = [aid for *_rest, aid in finalized]
        if len(planned) != len(set(planned)):
            die(f"Interne Asset-ID-Kollision in {work_id}: {planned}")

        member_lists: dict[str, list[dict]] = defaultdict(list)
        for path, ref, role, v_idx, aid in finalized:
            final_path = path
            if args.rename:
                final_path, did = rename_to_unique(path, aid, dry_run=args.dry_run)
                if did:
                    renamed_n += 1
                    print(f"    rename {path.name} → {final_path.name}")
            member_lists[role].append(
                {
                    "asset_id": aid,
                    "path": path_str(final_path, path_root),
                    "legacy_name": path.name,
                    "role": role,
                    "variant_index": v_idx,
                }
            )
            asset_n += 1

        enrich = empty_enrichment(canonical.year, canonical.year_source)
        work = {
            "work_id": work_id,
            "catalog": {
                "title": canonical.title,
                "work_group": canonical.work_group,
                "series": canonical.volume,
                "slug": canonical.slug,
                "number": canonical.number,
                "technique": None,
                "description": "",
                "keywords": [],
                "language": "de",
            },
            "creation_year": enrich["creation_year"],
            "technique": enrich["technique"],
            "members": {
                "stills": member_lists.get("still", []),
                "framed": member_lists.get("framed", []),
                "videos": member_lists.get("video", []),
            },
            "enrichment": {
                "year_needs_review": enrich["creation_year"]["needs_review"],
                "technique_needs_review": True,
                "link_videos_needs_review": canonical.work_group == "TL",
                "notes": canonical.notes or "",
            },
        }
        work = preserve_enrichment(old_works, work)
        works_out.append(work)
        print(
            f"  · {work_id}  "
            f"stills={len(work['members']['stills'])} "
            f"framed={len(work['members']['framed'])} "
            f"videos={len(work['members']['videos'])}  "
            f"year={work['creation_year'].get('value')!s}"
        )

        if args.split and not args.dry_run:
            split_dir = out_root / "sidecars" / "works"
            write_json(split_dir / f"{work_id}.json", work)

    catalog = {
        "schema": "huemmecke.catalog/v0",
        "updated_at": started,
        "run_id": run_id,
        "work_count": len(works_out),
        "asset_count": asset_n,
        "works": works_out,
    }

    if args.dry_run:
        print(f"\nDRY-RUN: keine Schreib-/Rename-Ops ({renamed_n} Renames geplant)")
    else:
        write_json(catalog_path, catalog)
        print(f"\nKatalog: {catalog_path}")
        print(f"  {len(works_out)} Werke, {asset_n} Assets, {renamed_n} umbenannt")


if __name__ == "__main__":
    main()
