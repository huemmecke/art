#!/usr/bin/env python3
"""MH-TEMP-mh-{jahr}-{uid}* → MH-{JAHR}-{UID}* umbenennen (ohne Pipeline-Rerun).

Nach einem Sidecar-Rebuild, der stabile Auto-IDs fälschlich als MH-TEMP
slugifiziert hat, stellt dieses Skript Dateinamen + catalog.json + Sidecars
wieder her. Kein Vision, kein Clustering — nur Rename/Rewrite.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import uuid
from pathlib import Path

from assign_work_ids import remap_also_on, rename_ready_tree, rewrite_member_paths
from paths import data_root, load_pipeline_config

# MH-TEMP-mh-2023-vfk1p6ga  /  MH-TEMP-mh-2023-vfk1p6ga__v1
TEMP_AUTO_RE = re.compile(
    r"^MH-TEMP-mh-(?P<year>\d{4}|xxxx)-(?P<uid>[a-z0-9]{6,12})(?P<rest>.*)$",
    re.IGNORECASE,
)
AUTO_ID_RE = re.compile(
    r"^MH-(?P<year>\d{4}|XXXX)-(?P<uid>[A-Z0-9]{6,12})$",
    re.IGNORECASE,
)


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def now_iso() -> str:
    import datetime as dt

    return dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


def recover_id(temp_id: str) -> str | None:
    """MH-TEMP-mh-2023-uid → MH-2023-UID (Rest-Suffixe gehören nicht zur work_id)."""
    m = TEMP_AUTO_RE.match(temp_id)
    if not m:
        return None
    if m.group("rest"):
        # work_id selbst sollte kein __vN haben; Member-Stems schon
        return None
    return f"MH-{m.group('year').upper()}-{m.group('uid').upper()}"


def recover_stem(stem: str) -> str | None:
    """Dateistem inkl. __vN / __videoN / __framed / __frontal."""
    m = TEMP_AUTO_RE.match(stem)
    if not m:
        return None
    return f"MH-{m.group('year').upper()}-{m.group('uid').upper()}{m.group('rest')}"


def rewrite_string_ids(text: str, id_map: dict[str, str]) -> str:
    # Längere Keys zuerst, damit Prefix-Kollisionen selten sind
    out = text
    for old, new in sorted(id_map.items(), key=lambda kv: -len(kv[0])):
        out = out.replace(old, new)
    return out


def main() -> None:
    p = argparse.ArgumentParser(
        description="MH-TEMP-mh-{jahr}-{uid} → MH-{JAHR}-{UID} (Dateien + Katalog)"
    )
    p.add_argument("--config", type=Path, default=None)
    p.add_argument("--catalog", type=Path, default=None)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    cfg = load_pipeline_config(args.config)
    root = data_root(cfg)
    catalog_path = args.catalog or (root / "catalog.json")
    if not catalog_path.is_file():
        die(f"catalog.json fehlt: {catalog_path}")

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    works = catalog.get("works") or []
    ready_root = root / "work" / "ready"

    print(f"Recover TEMP→Auto-ID run {uuid.uuid4().hex[:8]}")
    print(f"  catalog: {catalog_path}")
    print(f"  ready:   {ready_root}")
    if args.dry_run:
        print("  mode:    dry-run")

    id_map: dict[str, str] = {}
    skipped: list[str] = []
    used = {w.get("work_id") for w in works if w.get("work_id")}

    for work in works:
        old_id = work.get("work_id") or ""
        new_id = recover_id(old_id)
        if not new_id:
            if old_id.upper().startswith("MH-TEMP-"):
                skipped.append(old_id)
            continue
        if new_id in used and new_id != old_id:
            print(f"  !! Kollision {old_id} → {new_id} (Ziel schon vergeben) — skip")
            skipped.append(old_id)
            continue
        id_map[old_id] = new_id

    if not id_map:
        print("Nichts zu tun: keine MH-TEMP-mh-{jahr}-{uid} Work-IDs gefunden.")
        if skipped:
            print(f"  (andere MH-TEMP ohne Auto-Muster: {len(skipped)})")
        return

    print(f"  map: {len(id_map)} Werke")

    # Dateien umbenennen (work_id-Prefix)
    for old_id, new_id in sorted(id_map.items()):
        print(f"  · {old_id} → {new_id}")
        try:
            for line in rename_ready_tree(
                ready_root,
                old_id,
                new_id,
                dry_run=args.dry_run,
                work_root=root / "work",
            ):
                print(f"    {line}")
        except Exception as exc:
            die(f"Rename fehlgeschlagen {old_id}: {exc}")

        # Preview-Derivat
        prev = root / "derivatives" / "preview" / f"{old_id}.jpg"
        if prev.is_file():
            dest = prev.with_name(f"{new_id}.jpg")
            print(f"    preview {prev.name} → {dest.name}")
            if not args.dry_run:
                dest.parent.mkdir(parents=True, exist_ok=True)
                if dest.exists() and dest.resolve() != prev.resolve():
                    die(f"Preview-Ziel existiert: {dest}")
                shutil.move(str(prev), str(dest))

        # Sidecar-Dateien
        for side_dir in (
            root / "sidecars" / "works",
            root / "sidecars",
        ):
            if not side_dir.is_dir():
                continue
            for pth in sorted(side_dir.glob(f"{old_id}*")):
                if not pth.is_file():
                    continue
                new_name = pth.name.replace(old_id, new_id, 1)
                print(f"    sidecar {pth.relative_to(root)} → {new_name}")
                if not args.dry_run:
                    dest = pth.with_name(new_name)
                    if dest.exists() and dest.resolve() != pth.resolve():
                        die(f"Sidecar-Ziel existiert: {dest}")
                    shutil.move(str(pth), str(dest))

    # Orphan-Dateien in ready/, die denselben TEMP-Auto-Stem haben,
    # aber nicht als work_id im Katalog stehen (z.B. nur __frontal)
    if ready_root.is_dir():
        for pth in sorted(ready_root.iterdir()):
            if not pth.is_file():
                continue
            recovered = recover_stem(pth.stem)
            if not recovered or recovered == pth.stem:
                continue
            # schon durch rename_ready_tree erledigt?
            if any(pth.stem == old or pth.stem.startswith(f"{old}__") for old in id_map):
                continue
            dest = ready_root / f"{recovered}{pth.suffix.lower()}"
            print(f"  · orphan file {pth.name} → {dest.name}")
            if not args.dry_run:
                if dest.exists() and dest.resolve() != pth.resolve():
                    die(f"Ziel existiert: {dest}")
                shutil.move(str(pth), str(dest))

    # Katalog-Einträge
    for work in works:
        old_id = work.get("work_id") or ""
        new_id = id_map.get(old_id)
        if not new_id:
            continue
        work["work_id"] = new_id
        rewrite_member_paths(work, old_id, new_id)
        cat = work.setdefault("catalog", {})
        title = str(cat.get("title") or "")
        if title == old_id or title.lower() == old_id.lower():
            cat["title"] = ""
        enr = work.setdefault("enrichment", {})
        enr["id_scheme"] = "MH-{year}-{uid}"
        note = (enr.get("notes") or "").strip()
        tag = "TEMP→Auto-ID recover"
        if tag not in note:
            enr["notes"] = f"{note}; {tag}".strip("; ").strip()

    remap_also_on(works, id_map)

    # Roh-JSON-Pass für verbliebene String-Vorkommen (auch_on schon remapped)
    if not args.dry_run:
        catalog["updated_at"] = now_iso()
        catalog["work_count"] = len(works)
        raw = json.dumps(catalog, ensure_ascii=False, indent=2) + "\n"
        # safety: ersetze nur bekannte old→new Keys
        raw = rewrite_string_ids(raw, id_map)
        catalog_path.write_text(raw, encoding="utf-8")
        print(f"  geschrieben: {catalog_path}")

    print(f"Fertig: {len(id_map)} wiederhergestellt", end="")
    if skipped:
        print(f", {len(skipped)} andere MH-TEMP übersprungen")
    else:
        print()
    if args.dry_run:
        print("  (dry-run — nichts geschrieben)")
    if skipped:
        print("  Tipp: restliche MH-TEMP mit assign_work_ids.py (schnell, kein Vision)")


if __name__ == "__main__":
    main()
