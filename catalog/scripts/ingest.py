#!/usr/bin/env python3
"""T004: Rohmedien aus inbox nach work ingestieren."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import sys
import uuid
from pathlib import Path

from paths import data_root, ensure_layout, load_pipeline_config


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def media_kind(path: Path, image_exts: set[str], video_exts: set[str]) -> str | None:
    ext = path.suffix.lower().lstrip(".")
    if ext in image_exts:
        return "image"
    if ext in video_exts:
        return "video"
    return None


def iter_media(inbox: Path, image_exts: set[str], video_exts: set[str]) -> list[Path]:
    files: list[Path] = []
    for p in sorted(inbox.rglob("*")):
        if not p.is_file():
            continue
        if p.name.startswith("."):
            continue
        if media_kind(p, image_exts, video_exts) is None:
            continue
        files.append(p)
    return files


def file_sha256(path: Path, limit: int | None = None) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        if limit is None:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        else:
            h.update(f.read(limit))
    return h.hexdigest()


def unique_dest(dest: Path, collide: str) -> Path | None:
    if not dest.exists():
        return dest
    if collide == "skip":
        return None
    if collide == "error":
        raise FileExistsError(str(dest))
    # rename: name__2.ext, name__3.ext, …
    stem, suffix = dest.stem, dest.suffix
    parent = dest.parent
    n = 2
    while True:
        candidate = parent / f"{stem}__{n}{suffix}"
        if not candidate.exists():
            return candidate
        n += 1


def relative_under(path: Path, root: Path) -> Path:
    try:
        return path.relative_to(root)
    except ValueError:
        return Path(path.name)


def ingest_one(
    src: Path,
    inbox: Path,
    work: Path,
    *,
    image_exts: set[str],
    video_exts: set[str],
    collide: str,
    move: bool,
    dry_run: bool,
) -> dict:
    kind = media_kind(src, image_exts, video_exts)
    assert kind is not None
    rel = relative_under(src, inbox)
    dest = work / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    final = unique_dest(dest, collide)
    record = {
        "source": str(src),
        "source_rel": str(rel),
        "kind": kind,
        "ext": src.suffix.lower().lstrip("."),
        "bytes": src.stat().st_size,
        "sha256_1m": file_sha256(src, limit=1024 * 1024),
        "action": None,
        "dest": None,
        "status": "ok",
        "error": None,
    }
    if final is None:
        record["action"] = "skip_exists"
        record["dest"] = str(dest)
        record["status"] = "skipped"
        return record

    record["dest"] = str(final)
    record["action"] = "move" if move else "copy"
    if dry_run:
        record["action"] = f"dry_{record['action']}"
        return record

    if move:
        shutil.move(str(src), str(final))
    else:
        shutil.copy2(str(src), str(final))
    return record


def write_manifest(manifests: Path, run_id: str, meta: dict, rows: list[dict]) -> Path:
    manifests.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = manifests / f"ingest_{stamp}_{run_id[:8]}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        f.write(json.dumps({"type": "run", **meta}, ensure_ascii=False) + "\n")
        for row in rows:
            f.write(json.dumps({"type": "asset", **row}, ensure_ascii=False) + "\n")
    return path


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Ingest Rohmedien inbox → work")
    p.add_argument("--data-root", help="Override CATALOG_DATA_ROOT / config data_root")
    p.add_argument("--inbox", help="Inbox-Ordner (Default: <data-root>/inbox)")
    p.add_argument("--work", help="Work-Ordner (Default: <data-root>/work)")
    p.add_argument("--move", action="store_true", help="Verschieben statt kopieren")
    p.add_argument("--dry-run", action="store_true", help="Nur planen, nichts schreiben")
    p.add_argument(
        "--collide",
        choices=["rename", "skip", "error"],
        help="Bei Namenskollision (Default aus config)",
    )
    p.add_argument("--config", type=Path, help="pipeline.yaml")
    return p


def main() -> None:
    args = build_parser().parse_args()
    config = load_pipeline_config(args.config)
    ingest_cfg = config.get("ingest") or {}
    image_exts = {e.lower() for e in ingest_cfg.get("image_exts", [])}
    video_exts = {e.lower() for e in ingest_cfg.get("video_exts", [])}
    collide = args.collide or ingest_cfg.get("collide", "rename")

    root = data_root(config) if not args.data_root else Path(os.path.expanduser(args.data_root)).resolve()
    layout = ensure_layout(root)
    inbox = Path(args.inbox).expanduser().resolve() if args.inbox else layout["inbox"]
    work = Path(args.work).expanduser().resolve() if args.work else layout["work"]
    work.mkdir(parents=True, exist_ok=True)

    if not inbox.is_dir():
        die(f"Inbox fehlt: {inbox}")

    run_id = str(uuid.uuid4())
    started = dt.datetime.now().isoformat(timespec="seconds")
    files = iter_media(inbox, image_exts, video_exts)
    rows: list[dict] = []
    counts = {"ok": 0, "skipped": 0, "error": 0, "image": 0, "video": 0}

    print(f"Ingest run {run_id[:8]}")
    print(f"  inbox: {inbox}")
    print(f"  work:  {work}")
    print(f"  files: {len(files)}  collide={collide}  mode={'move' if args.move else 'copy'}"
          f"{'  DRY-RUN' if args.dry_run else ''}")

    for src in files:
        try:
            row = ingest_one(
                src,
                inbox,
                work,
                image_exts=image_exts,
                video_exts=video_exts,
                collide=collide,
                move=args.move,
                dry_run=args.dry_run,
            )
        except Exception as e:  # noqa: BLE001 — pro Datei isolieren
            row = {
                "source": str(src),
                "source_rel": str(relative_under(src, inbox)),
                "kind": media_kind(src, image_exts, video_exts),
                "ext": src.suffix.lower().lstrip("."),
                "bytes": src.stat().st_size if src.exists() else None,
                "sha256_1m": None,
                "action": None,
                "dest": None,
                "status": "error",
                "error": str(e),
            }
        rows.append(row)
        status = row.get("status") or "ok"
        counts[status] = counts.get(status, 0) + 1
        kind = row.get("kind")
        if kind in counts:
            counts[kind] += 1
        mark = {"ok": "✓", "skipped": "·", "error": "✗"}.get(status, "?")
        print(f"  {mark} {row.get('source_rel')} → {row.get('dest') or '-'} [{row.get('action')}]")

    meta = {
        "run_id": run_id,
        "started_at": started,
        "finished_at": dt.datetime.now().isoformat(timespec="seconds"),
        "inbox": str(inbox),
        "work": str(work),
        "move": args.move,
        "dry_run": args.dry_run,
        "collide": collide,
        "counts": counts,
        "total": len(rows),
    }
    if args.dry_run:
        print("\nDRY-RUN: kein Manifest geschrieben")
    else:
        manifest = write_manifest(layout["manifests"], run_id, meta, rows)
        print(f"\nManifest: {manifest}")

    print(
        f"Fertig: {counts.get('ok', 0)} ok, "
        f"{counts.get('skipped', 0)} skipped, "
        f"{counts.get('error', 0)} error "
        f"(images={counts.get('image', 0)}, videos={counts.get('video', 0)})"
    )
    if counts.get("error", 0):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
