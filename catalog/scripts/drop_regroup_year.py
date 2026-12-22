#!/usr/bin/env python3
"""Entfernt das Jahr aus den regroup_inbox-IDs.

MH-2026-ABCDEF12.jpg → MH-ABCDEF12.jpg
Gruppen und Dateizuordnung bleiben. catalog.json wird mitgezogen.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from paths import data_root  # noqa: E402

YEAR_ID = re.compile(r"^MH-(?:\d{4}|XXXX)-(.+)$", re.I)


def strip_year(value: str) -> str:
    m = YEAR_ID.match(value)
    if not m:
        return value
    return f"MH-{m.group(1)}"


def main() -> None:
    root = data_root()
    werk = Path.home() / "CatalogData" / "werkarchiv"
    if not (root / "catalog.json").is_file() and (werk / "catalog.json").is_file():
        root = werk
    catalog_path = root / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    ready = root / "work" / "ready"

    changed = 0
    for work in catalog.get("works") or []:
        old_id = work.get("work_id") or ""
        new_id = strip_year(old_id)
        members = []
        bag = work.get("members") or {}
        for role in ("stills", "framed", "videos"):
            members.extend(bag.get(role) or [])

        for m in members:
            old_name = Path(m.get("path") or "").name
            new_name = old_name.replace(old_id, new_id, 1) if old_id else old_name
            src = ready / old_name
            dest = ready / new_name
            if src.is_file() and src != dest:
                if dest.exists():
                    raise SystemExit(f"Ziel existiert: {dest}")
                src.rename(dest)
            if m.get("asset_id"):
                m["asset_id"] = str(m["asset_id"]).replace(old_id, new_id, 1)
            m["path"] = f"work/ready/{new_name}"

        if new_id != old_id:
            work["work_id"] = new_id
            if (work.get("catalog") or {}).get("title") == old_id:
                work["catalog"]["title"] = new_id
            changed += 1
            print(f"  {old_id} → {new_id}")
        work["creation_year"] = {"value": None, "source": None, "needs_review": True}

    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Umbenannt: {changed}")
    print(f"Katalog: {catalog_path}")


if __name__ == "__main__":
    main()
