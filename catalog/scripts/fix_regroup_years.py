#!/usr/bin/env python3
"""Korrigiert Jahre nach regroup_inbox.

MH-2026-… entstand, weil fehlendes EXIF durch das Kopierdatum ersetzt wurde.
Dieses Skript liest das Datum erneut aus den Originalen in inbox/bilder und
inbox/videos. Ohne echtes Aufnahmedatum wird das Jahr XXXX.
Die Gruppen selbst bleiben unverändert; nur Jahr und Dateinamen werden angepasst.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from media_meta import read_path_capture  # noqa: E402
from paths import data_root  # noqa: E402

try:
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = None
except ImportError:
    pass


def find_original(root: Path, legacy: str) -> Path | None:
    for folder in (root / "inbox" / "bilder", root / "inbox" / "videos"):
        direct = folder / legacy
        if direct.is_file():
            return direct
        if folder.is_dir():
            hits = list(folder.rglob(legacy))
            if hits:
                return hits[0]
    return None


def year_of(paths: list[Path]) -> tuple[str, str | None]:
    trusted = []
    for p in paths:
        if not p or not p.is_file():
            continue
        info = read_path_capture(p)
        when = info.get("datetime")
        src = info.get("source")
        if when is None or src not in {"exif", "quicktime"}:
            continue
        trusted.append((when, src))
    if not trusted:
        return "XXXX", None
    when, src = min(trusted, key=lambda t: t[0])
    return f"{when.year:04d}", src


def rewrite_id(old: str, year: str) -> str:
    # MH-2026-ABCDEF12 → MH-2021-ABCDEF12 / MH-XXXX-ABCDEF12
    parts = old.split("-")
    if len(parts) >= 3 and parts[0] == "MH":
        parts[1] = year
        return "-".join(parts)
    return old


def main() -> None:
    root = data_root()
    werk = Path.home() / "CatalogData" / "werkarchiv"
    if not (root / "catalog.json").is_file() and (werk / "catalog.json").is_file():
        root = werk
    catalog_path = root / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    ready = root / "work" / "ready"

    changed = 0
    missing_date = 0
    for work in catalog.get("works") or []:
        members = []
        bag = work.get("members") or {}
        for role in ("stills", "framed", "videos"):
            members.extend(bag.get(role) or [])
        originals = []
        for m in members:
            legacy = m.get("legacy_name") or ""
            originals.append(find_original(root, legacy))
        year, src = year_of([p for p in originals if p])
        if year == "XXXX":
            missing_date += 1
        old_id = work.get("work_id") or ""
        new_id = rewrite_id(old_id, year)
        if new_id == old_id and (work.get("creation_year") or {}).get("value") == (
            None if year == "XXXX" else int(year)
        ):
            work["creation_year"] = {
                "value": None if year == "XXXX" else int(year),
                "source": src,
                "needs_review": year == "XXXX",
            }
            continue

        # Dateien umbenennen
        for m in members:
            old_asset = m.get("asset_id") or ""
            new_asset = old_asset.replace(old_id, new_id, 1) if old_id else old_asset
            old_path = ready / Path(m.get("path") or "").name
            if not old_path.is_file():
                continue
            new_name = old_path.name.replace(old_id, new_id, 1)
            new_path = ready / new_name
            if old_path != new_path:
                if new_path.exists():
                    raise SystemExit(f"Ziel existiert: {new_path}")
                old_path.rename(new_path)
            m["asset_id"] = new_asset
            m["path"] = f"work/ready/{new_name}"

        work["work_id"] = new_id
        if (work.get("catalog") or {}).get("title") == old_id:
            work["catalog"]["title"] = new_id
        pres = work.get("presentation") or {}
        fid = pres.get("frontal_asset_id")
        if isinstance(fid, str) and old_id in fid:
            pres["frontal_asset_id"] = fid.replace(old_id, new_id, 1)
        work["creation_year"] = {
            "value": None if year == "XXXX" else int(year),
            "source": src,
            "needs_review": year == "XXXX",
        }
        changed += 1
        print(f"  {old_id} → {new_id} ({src or 'kein Datum'})")

    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Geändert: {changed}  ohne Aufnahmedatum: {missing_date}")
    print(f"Katalog: {catalog_path}")


if __name__ == "__main__":
    main()
