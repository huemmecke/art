#!/usr/bin/env python3
"""Stabile Werk-IDs: MH-{JAHR}-{UID} aus EXIF-Datum + Datei-Hash.

Titel/Beschreibung/Keywords bleiben in catalog.json — nicht im Dateinamen.
UID ist inhaltsstabil (Hash der Primary-Datei) und innerhalb des Künstler-Präfix einzigartig.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import uuid
from pathlib import Path

from paths import data_root, load_pipeline_config

# Finale WV-IDs mit Werkgruppe/Slug nicht anfassen
FINAL_WV_RE = re.compile(
    r"^MH-\d{4}-(ARTC|PRINT|WQT|INNR|LETR|TL|MISC)(-V\d+)?-[a-z0-9-]+$",
    re.I,
)
AUTO_ID_RE = re.compile(r"^MH-(?P<year>\d{4}|XXXX)-(?P<uid>[A-Z0-9]{6,12})$", re.I)
CAMERA_OR_TEMP_RE = re.compile(r"^(IMG|DSC|MH-TEMP|MH-XXXX)", re.I)

# Crockford Base32 ohne I,L,O,U
_B32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def now_iso() -> str:
    return dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


def to_b32(data: bytes, length: int = 8) -> str:
    n = int.from_bytes(data, "big")
    out = []
    for _ in range(length):
        out.append(_B32[n & 31])
        n >>= 5
    return "".join(reversed(out))


def file_uid(path: Path, length: int = 8) -> str:
    h = hashlib.blake2b(digest_size=16)
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return to_b32(h.digest(), length)


def read_exif_datetime(path: Path) -> dt.datetime | None:
    """DateTimeOriginal / DateTime aus EXIF."""
    try:
        from PIL import Image
        from PIL.ExifTags import TAGS

        try:
            import pillow_heif

            pillow_heif.register_heif_opener()
        except ImportError:
            pass
        with Image.open(path) as im:
            exif = im.getexif()
            if not exif:
                return None
            # 36867 DateTimeOriginal, 306 DateTime
            for tag_id in (36867, 306, 36868):
                raw = exif.get(tag_id)
                if not raw:
                    # nested IFD
                    continue
                text = str(raw).strip()
                for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y:%m:%d"):
                    try:
                        return dt.datetime.strptime(text[:19], fmt)
                    except ValueError:
                        continue
            # named tags fallback
            tagged = {TAGS.get(k, k): v for k, v in exif.items()}
            for key in ("DateTimeOriginal", "DateTime", "DateTimeDigitized"):
                raw = tagged.get(key)
                if not raw:
                    continue
                text = str(raw).strip()
                try:
                    return dt.datetime.strptime(text[:19], "%Y:%m:%d %H:%M:%S")
                except ValueError:
                    continue
    except Exception:
        pass
    # piexif fallback
    try:
        import piexif

        exif_dict = piexif.load(str(path))
        for ifd in ("Exif", "0th"):
            block = exif_dict.get(ifd) or {}
            for key in (piexif.ExifIFD.DateTimeOriginal, piexif.ImageIFD.DateTime):
                raw = block.get(key)
                if not raw:
                    continue
                text = raw.decode("utf-8", errors="ignore") if isinstance(raw, bytes) else str(raw)
                try:
                    return dt.datetime.strptime(text[:19], "%Y:%m:%d %H:%M:%S")
                except ValueError:
                    continue
    except Exception:
        pass
    return None


def best_capture_dt(paths: list[Path]) -> tuple[dt.datetime | None, str]:
    """Frühestes EXIF-Datum; sonst mtime der Primary."""
    found: list[dt.datetime] = []
    for p in paths:
        if not p.is_file():
            continue
        d = read_exif_datetime(p)
        if d:
            found.append(d)
    if found:
        return min(found), "exif"
    for p in paths:
        if p.is_file():
            return dt.datetime.fromtimestamp(p.stat().st_mtime), "mtime"
    return None, "none"


def year_token(when: dt.datetime | None, year_min: int, year_max: int) -> str:
    if when is None:
        return "XXXX"
    y = when.year
    if y < year_min or y > year_max:
        return "XXXX"
    return f"{y:04d}"


def member_paths(work: dict, root: Path) -> list[Path]:
    out: list[Path] = []
    for role in ("stills", "framed", "videos"):
        for m in (work.get("members") or {}).get(role) or []:
            rel = m.get("path")
            if not rel:
                continue
            p = Path(rel)
            if not p.is_absolute():
                p = root / p
            out.append(p)
    return out


def primary_path(work: dict, root: Path) -> Path | None:
    stills = (work.get("members") or {}).get("stills") or []
    if not stills:
        return None
    stills = sorted(stills, key=lambda s: int(s.get("variant_index") or 0))
    rel = stills[0].get("path")
    if not rel:
        return None
    p = Path(rel)
    if not p.is_absolute():
        p = root / p
    return p if p.is_file() else None


def rewrite_member_paths(work: dict, old_id: str, new_id: str) -> None:
    for role in ("stills", "framed", "videos"):
        for m in (work.get("members") or {}).get(role) or []:
            aid = m.get("asset_id") or ""
            path = m.get("path") or ""
            if aid == old_id or aid.startswith(f"{old_id}__"):
                m["asset_id"] = aid.replace(old_id, new_id, 1)
            if old_id in path:
                m["path"] = (
                    path.replace(f"/{old_id}/", f"/{new_id}/")
                    .replace(f"/{old_id}.", f"/{new_id}.")
                    .replace(f"/{old_id}__", f"/{new_id}__")
                )


def rename_ready_tree(ready_root: Path, old_id: str, new_id: str, *, dry_run: bool) -> list[str]:
    log: list[str] = []
    src_dir = ready_root / old_id
    dst_dir = ready_root / new_id
    if not src_dir.is_dir():
        for p in ready_root.glob(f"{old_id}*"):
            if p.is_file():
                new_name = p.name.replace(old_id, new_id, 1)
                log.append(f"{p.name} → {new_name}")
                if not dry_run:
                    p.rename(ready_root / new_name)
        return log
    if dst_dir.exists():
        raise RuntimeError(f"Zielordner existiert bereits: {dst_dir}")
    log.append(f"dir {old_id}/ → {new_id}/")
    if dry_run:
        for p in sorted(src_dir.iterdir()):
            if p.is_file():
                log.append(f"  {p.name} → {p.name.replace(old_id, new_id, 1)}")
        return log
    tmp = ready_root / f".__tmp_{uuid.uuid4().hex[:8]}_{new_id}"
    src_dir.rename(tmp)
    tmp.rename(dst_dir)
    for p in list(dst_dir.iterdir()):
        if p.is_file() and old_id in p.name:
            new_name = p.name.replace(old_id, new_id, 1)
            p.rename(p.with_name(new_name))
            log.append(f"  → {new_name}")
    return log


def needs_reassign(work_id: str, *, force: bool) -> bool:
    if force:
        return not bool(FINAL_WV_RE.match(work_id))
    if FINAL_WV_RE.match(work_id):
        return False
    if AUTO_ID_RE.match(work_id):
        return False  # schon stabile Auto-ID
    return True


def main() -> None:
    p = argparse.ArgumentParser(
        description="MH-{JAHR}-{UID} aus EXIF + Hash; Meta bleibt in catalog.json"
    )
    p.add_argument("--config", type=Path, default=None)
    p.add_argument("--catalog", type=Path, default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--force", action="store_true", help="Auch bestehende Auto-IDs neu ableiten")
    args = p.parse_args()

    cfg = load_pipeline_config(args.config)
    ident = cfg.get("identity") or {}
    prefix = str(ident.get("artist_prefix") or "MH").upper()
    uid_len = int(ident.get("uid_length") or 8)
    ocr = cfg.get("ocr_year") or {}
    year_min = int(ocr.get("year_min") or 1980)
    year_max = int(ocr.get("year_max") or 2100)

    root = data_root(cfg)
    catalog_path = args.catalog or (root / "catalog.json")
    if not catalog_path.is_file():
        die(f"catalog.json fehlt: {catalog_path}")

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    works = catalog.get("works") or []
    ready_root = root / "work" / "ready"
    used = {w.get("work_id") for w in works if w.get("work_id")}

    print(f"Assign work IDs run {uuid.uuid4().hex[:8]}")
    print(f"  catalog: {catalog_path}")
    print(f"  prefix:  {prefix}  (unique pro Künstler)")
    print(f"  ready:   {ready_root}")

    changed = 0
    skipped = 0

    for work in works:
        old_id = work.get("work_id") or ""
        if not old_id:
            continue
        if not needs_reassign(old_id, force=args.force):
            skipped += 1
            continue

        primary = primary_path(work, root)
        if primary is None:
            print(f"  skip {old_id}: keine Primary-Datei")
            skipped += 1
            continue

        paths = member_paths(work, root)
        when, date_src = best_capture_dt(paths or [primary])
        year = year_token(when, year_min, year_max)
        uid = file_uid(primary, uid_len)
        new_id = f"{prefix}-{year}-{uid}"

        # Kollision: UID-Suffix verlängern
        base_uid = uid
        n = 0
        while new_id in used and new_id != old_id:
            n += 1
            uid = to_b32(hashlib.blake2b(f"{base_uid}-{n}".encode(), digest_size=8).digest(), uid_len)
            new_id = f"{prefix}-{year}-{uid}"

        if new_id == old_id:
            # Datum/Meta trotzdem nachziehen
            pass
        else:
            print(
                f"  · {old_id} → {new_id}  "
                f"(Jahr={year} via {date_src}"
                f"{', ' + when.date().isoformat() if when else ''})"
            )
            try:
                for line in rename_ready_tree(ready_root, old_id, new_id, dry_run=args.dry_run):
                    print(f"    {line}")
            except Exception as exc:
                print(f"  !! {old_id}: {exc}")
                continue
            used.discard(old_id)
            used.add(new_id)
            work["work_id"] = new_id
            rewrite_member_paths(work, old_id, new_id)
            prev = root / "derivatives" / "preview" / f"{old_id}.jpg"
            if prev.is_file() and not args.dry_run:
                prev.rename(prev.with_name(f"{new_id}.jpg"))

        # Meta in catalog (Sidecar-Felder) — nicht im Dateinamen
        cy = work.setdefault(
            "creation_year",
            {"value": None, "source": None, "confidence": None, "needs_review": True},
        )
        if when and year != "XXXX":
            cy["value"] = int(year)
            cy["source"] = date_src
            cy["confidence"] = 0.9 if date_src == "exif" else 0.5
            cy["needs_review"] = date_src != "exif"
        elif cy.get("value") is None:
            cy["needs_review"] = True

        cap = work.setdefault("capture", {})
        if when:
            cap["datetime"] = when.replace(microsecond=0).isoformat()
            cap["source"] = date_src
        cap["id_scheme"] = "artist_year_uid"
        cap["artist_prefix"] = prefix
        cap["content_uid"] = AUTO_ID_RE.match(work["work_id"]).group("uid") if AUTO_ID_RE.match(work["work_id"]) else uid

        cat = work.setdefault("catalog", {})
        # Titel aus Vision behalten; nicht durch ID ersetzen
        if not cat.get("title") or cat.get("title") == old_id or CAMERA_OR_TEMP_RE.match(str(cat.get("title"))):
            # Anzeige-Titel optional aus legacy / leer lassen für Review
            cat.setdefault("title", "")
        cat.setdefault("language", "de")

        enr = work.setdefault("enrichment", {})
        enr["id_scheme"] = "MH-{year}-{uid}"
        enr["id_needs_review"] = year == "XXXX" or date_src != "exif"
        note = (enr.get("notes") or "").strip()
        tag = "Auto-ID (Jahr+UID); Titel/Keywords nur in catalog.json"
        if tag not in note:
            enr["notes"] = f"{note}; {tag}".strip("; ").strip()

        changed += 1

    if changed and not args.dry_run:
        catalog["updated_at"] = now_iso()
        catalog["work_count"] = len(works)
        catalog_path.write_text(
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"  geschrieben: {catalog_path}")

    print(f"Fertig: {changed} aktualisiert, {skipped} übersprungen")
    if args.dry_run:
        print("  (dry-run — nichts geschrieben)")


if __name__ == "__main__":
    main()
