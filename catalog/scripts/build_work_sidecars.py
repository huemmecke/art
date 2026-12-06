#!/usr/bin/env python3
"""Werk-Sidecars aus Test-/Pilotbildern: Gruppierung Still+Framed(+Video), Metadaten nachpflegbar."""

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


def rel_to_repo(path: Path, repo: Path) -> str:
    try:
        return str(path.resolve().relative_to(repo.resolve()))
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
            if p.is_file() and not p.name.startswith("."):
                # skip already-written sidecars / manifests
                parts = set(p.parts)
                if "sidecars" in parts or "manifests" in parts or "derivatives" in parts:
                    continue
                files.append(p)
    return files


def asset_id_for(ref: WorkRef, *, role: str, variant_index: int = 0) -> str:
    if role == "framed":
        return f"{ref.work_id}__framed"
    if role == "video":
        return f"{ref.work_id}__video" if not ref.work_id.startswith("MH-TL-") else ref.work_id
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
        "description": "",
        "keywords": [],
    }


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_asset_sidecar(
    *,
    asset_id: str,
    ref: WorkRef,
    role: str,
    path: Path,
    repo: Path,
    media_type: str,
    members_summary: dict,
) -> dict:
    enrich = empty_enrichment(ref.year, ref.year_source)
    payload = {
        "schema": "huemmecke.catalog.sidecar/v0",
        "asset_id": asset_id,
        "work_id": ref.work_id,
        "media_type": media_type,
        "source": {
            "original_path": rel_to_repo(path, repo),
            "legacy_name": path.name,
            "captured_at": None,
            "ingested_at": dt.datetime.now().isoformat(timespec="seconds"),
        },
        "identity": {
            "qr_raw": None,
            "qr_ok": False,
            "id_source": "legacy_filename" if ref.parse_ok else "temp",
        },
        "work": {
            "work_id": ref.work_id,
            "role": role,  # still | framed | video
            "members": members_summary,
        },
        "creation_year": enrich["creation_year"],
        "technique": enrich["technique"],
        "orientation": {"applied_degrees": 0, "exif_orientation": None},
        "catalog": {
            "title": ref.title,
            "description": enrich["description"],
            "keywords": enrich["keywords"],
            "work_group": ref.work_group,
            "series": ref.volume,
            "language": "de",
        },
        "derivatives": {
            "master": None,
            "highres": None,
            "web": None,
            "thumb": None,
            "framed": rel_to_repo(path, repo) if role == "framed" else None,
        },
        "models": {"vision": None, "ocr": None, "processed_at": None},
        "review": {
            "flags": [],
            "notes": ref.notes or "",
        },
    }
    if not ref.parse_ok:
        payload["review"]["flags"].append("parse_uncertain")
    if enrich["creation_year"]["needs_review"]:
        payload["review"]["flags"].append("year_needs_review")
    payload["review"]["flags"].append("technique_needs_review")
    if media_type == "video":
        payload["video"] = {
            "duration_sec": None,
            "proxy": None,
            "poster": None,
            "keyframes": [],
            "linked_work_id": None if ref.work_group == "TL" else ref.work_id,
        }
    return payload


def build_work_sidecar(
    *,
    work_id: str,
    ref: WorkRef,
    members: dict[str, list[dict]],
) -> dict:
    enrich = empty_enrichment(ref.year, ref.year_source)
    return {
        "schema": "huemmecke.catalog.work/v0",
        "work_id": work_id,
        "catalog": {
            "title": ref.title,
            "work_group": ref.work_group,
            "series": ref.volume,
            "slug": ref.slug,
            "number": ref.number,
            "technique": None,
            "description": "",
            "keywords": [],
            "language": "de",
        },
        "creation_year": enrich["creation_year"],
        "technique": enrich["technique"],
        "members": {
            "stills": members.get("still", []),
            "framed": members.get("framed", []),
            "videos": members.get("video", []),
        },
        "enrichment": {
            "year_needs_review": enrich["creation_year"]["needs_review"],
            "technique_needs_review": True,
            "link_videos_needs_review": ref.work_group == "TL",
            "notes": ref.notes or "",
        },
        "updated_at": dt.datetime.now().isoformat(timespec="seconds"),
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Werk- und Asset-Sidecars aus Pilot-/Testmedien erzeugen"
    )
    p.add_argument(
        "--source",
        action="append",
        type=Path,
        help="Quellordner/Datei (mehrfach). Default: $CATALOG_DATA_ROOT/work oder Pilot-Inbox",
    )
    p.add_argument(
        "--out",
        type=Path,
        help="Ausgabe-Root (enthält sidecars/). Default: $CATALOG_DATA_ROOT oder catalog/fixtures",
    )
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--config", type=Path)
    return p


def catalog_data_available(config: dict) -> Path | None:
    if os.environ.get("CATALOG_DATA_ROOT"):
        return data_root(config)
    # local-paths.env oft gesourced → data_root liest Env; sonst cfg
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


def main() -> None:
    args = build_parser().parse_args()
    config = load_pipeline_config(args.config)
    repo = CATALOG_ROOT.parent

    sources = args.source or default_sources(repo, config)
    sources = [p.expanduser().resolve() for p in sources]

    out_root = (
        args.out.expanduser().resolve()
        if args.out
        else default_out(config)
    )
    sidecars_dir = out_root / "sidecars"
    works_dir = sidecars_dir / "works"

    files = iter_media(sources)
    # Prefer inbox images + uploads/*.mp4; skip nested non-media noise
    media = [
        p
        for p in files
        if p.suffix.lower() in IMAGE_EXTS | VIDEO_EXTS
        and "eva-mats" not in str(p)
    ]
    # Deduplicate by resolved path
    seen: set[Path] = set()
    unique: list[Path] = []
    for p in media:
        rp = p.resolve()
        if rp in seen:
            continue
        seen.add(rp)
        unique.append(rp)
    media = unique

    buckets: dict[str, list[tuple[Path, WorkRef, str]]] = defaultdict(list)
    for path in media:
        ref = parse_legacy_path(path.name)
        role = role_for(path, ref)
        buckets[ref.work_id].append((path, ref, role))

    run_id = str(uuid.uuid4())
    print(f"Work-sidecars run {run_id[:8]}")
    print(f"  sources: {', '.join(str(s) for s in sources)}")
    print(f"  out:     {out_root}")
    print(f"  media:   {len(media)} → {len(buckets)} Werke"
          f"{'  DRY-RUN' if args.dry_run else ''}")

    if not args.dry_run:
        works_dir.mkdir(parents=True, exist_ok=True)
        sidecars_dir.mkdir(parents=True, exist_ok=True)

    asset_rows = 0
    for work_id, items in sorted(buckets.items()):
        # Prefer a still with parse_ok as canonical ref
        stills = [t for t in items if t[2] == "still"]
        canonical = (stills or items)[0][1]
        for _p, r, _role in items:
            if r.parse_ok and not r.framed:
                canonical = r
                break

        # Varianten-Indizes eindeutig machen (0 = primary)
        finalized: list[tuple[Path, WorkRef, str, int, str]] = []
        used: set[int] = set()
        auto_v = 1
        primary_picked = False
        items_sorted = sorted(
            items, key=lambda t: (t[1].variant_index, t[0].name)
        )
        for path, ref, role in items_sorted:
            if role != "still":
                finalized.append((path, ref, role, 0, asset_id_for(ref, role=role)))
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

        member_lists: dict[str, list[dict]] = defaultdict(list)
        for path, ref, role, v_idx, aid in finalized:
            member_lists[role].append(
                {
                    "asset_id": aid,
                    "path": rel_to_repo(path, repo),
                    "legacy_name": path.name,
                    "role": role,
                    "variant_index": v_idx,
                }
            )

        members_summary = {
            "stills": [m["asset_id"] for m in member_lists.get("still", [])],
            "framed": [m["asset_id"] for m in member_lists.get("framed", [])],
            "videos": [m["asset_id"] for m in member_lists.get("video", [])],
        }

        work_payload = build_work_sidecar(
            work_id=work_id, ref=canonical, members=member_lists
        )
        print(
            f"  · {work_id}  "
            f"stills={len(member_lists.get('still', []))} "
            f"framed={len(member_lists.get('framed', []))} "
            f"videos={len(member_lists.get('video', []))}  "
            f"year={canonical.year!s}"
        )

        if not args.dry_run:
            write_json(works_dir / f"{work_id}.json", work_payload)

        for path, ref, role, _v_idx, aid in finalized:
            media_type = "video" if role == "video" else "image"
            payload = build_asset_sidecar(
                asset_id=aid,
                ref=ref,
                role=role,
                path=path,
                repo=repo,
                media_type=media_type,
                members_summary=members_summary,
            )
            asset_rows += 1
            if not args.dry_run:
                write_json(sidecars_dir / f"{aid}.json", payload)

    # Index
    index = {
        "schema": "huemmecke.catalog.work_index/v0",
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "run_id": run_id,
        "work_count": len(buckets),
        "asset_count": asset_rows,
        "works": sorted(buckets.keys()),
    }
    if args.dry_run:
        print("\nDRY-RUN: keine Dateien geschrieben")
    else:
        write_json(works_dir / "_index.json", index)
        print(f"\nGeschrieben: {len(buckets)} Werke, {asset_rows} Asset-Sidecars")
        print(f"  {works_dir}")


if __name__ == "__main__":
    main()
