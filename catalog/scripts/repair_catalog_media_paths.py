#!/usr/bin/env python3
"""Katalog-Pfade an flaches work/ready/ anbinden (nach TEMP-Recover / Rename).

Nur Pfade in catalog.json korrigieren — keine Datei-Renames.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from paths import data_root, load_pipeline_config

TEMP_AUTO = re.compile(
    r"^MH-TEMP-mh-(?P<year>\d{4}|xxxx)-(?P<uid>[a-z0-9]{6,12})(?P<rest>.*)$",
    re.I,
)


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def now_iso() -> str:
    import datetime as dt

    return dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


def index_ready(ready: Path) -> dict[str, Path]:
    """stem.lower() → Path (erste Datei gewinnt)."""
    out: dict[str, Path] = {}
    if not ready.is_dir():
        return out
    for p in ready.iterdir():
        if not p.is_file() or p.name.startswith("."):
            continue
        out.setdefault(p.stem.lower(), p)
    return out


def candidate_stems(asset_id: str, path_str: str) -> list[str]:
    stems: list[str] = []
    if asset_id:
        stems.append(asset_id)
    if path_str:
        stems.append(Path(path_str).stem)
    for s in list(stems):
        m = TEMP_AUTO.match(s)
        if m:
            stems.append(
                f"MH-{m.group('year').upper()}-{m.group('uid').upper()}{m.group('rest') or ''}"
            )
        if s.upper().startswith("MH-TEMP-"):
            stems.append(s[8:])  # strip MH-TEMP-
    # unique preserve order
    seen: set[str] = set()
    out: list[str] = []
    for s in stems:
        key = s.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out


def find_file(index: dict[str, Path], asset_id: str, path_str: str) -> Path | None:
    for stem in candidate_stems(asset_id, path_str):
        hit = index.get(stem.lower())
        if hit is not None:
            return hit
    return None


def main() -> None:
    p = argparse.ArgumentParser(description="catalog.json media paths → work/ready flach")
    p.add_argument("--config", type=Path, default=None)
    p.add_argument("--catalog", type=Path, default=None)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    cfg = load_pipeline_config(args.config)
    root = data_root(cfg)
    catalog_path = args.catalog or (root / "catalog.json")
    ready = root / "work" / "ready"
    if not catalog_path.is_file():
        die(f"catalog.json fehlt: {catalog_path}")
    if not ready.is_dir():
        die(f"ready/ fehlt: {ready}")

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    index = index_ready(ready)
    print(f"Repair media paths")
    print(f"  catalog: {catalog_path}")
    print(f"  ready:   {ready} ({len(index)} Dateien)")
    if args.dry_run:
        print("  mode: dry-run")

    fixed = 0
    missing = 0
    ok = 0

    for work in catalog.get("works") or []:
        members = work.get("members") or {}
        for role in ("stills", "framed", "videos"):
            for m in members.get(role) or []:
                if not isinstance(m, dict):
                    continue
                aid = str(m.get("asset_id") or "")
                old = str(m.get("path") or "")
                # schon ok?
                cur = Path(old) if Path(old).is_absolute() else root / old
                if cur.is_file():
                    # normalisieren auf relativ work/ready/…
                    rel = str(cur.resolve().relative_to(root.resolve())).replace("\\", "/")
                    if rel != old:
                        print(f"  · norm {old} → {rel}")
                        if not args.dry_run:
                            m["path"] = rel
                        fixed += 1
                    else:
                        ok += 1
                    continue
                hit = find_file(index, aid, old)
                if hit is None:
                    missing += 1
                    if missing <= 12:
                        print(f"  !! fehlt asset={aid!r} path={old!r}")
                    continue
                rel = str(hit.resolve().relative_to(root.resolve())).replace("\\", "/")
                print(f"  · {old or '(leer)'} → {rel}")
                if not args.dry_run:
                    m["path"] = rel
                fixed += 1

    print(f"Fertig: {fixed} korrigiert, {ok} ok, {missing} fehlend")
    if args.dry_run:
        print("  (dry-run — nichts geschrieben)")
        return
    if fixed:
        catalog["updated_at"] = now_iso()
        catalog_path.write_text(
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"  geschrieben: {catalog_path}")


if __name__ == "__main__":
    main()
