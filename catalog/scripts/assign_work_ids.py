#!/usr/bin/env python3
"""Stabile Werk-IDs: MH-{JAHR}-{UID} aus Capture-Datum + Datei-Hash.

Titel/Beschreibung/Keywords bleiben in catalog.json — nicht im Dateinamen.
UID ist inhaltsstabil (Hash der Primary-Datei) und innerhalb des Künstler-Präfix einzigartig.

Capture-Quellen:
  - Still: EXIF DateTimeOriginal (+ optional GPS)
  - Video/MOV: QuickTime creationdate + location.ISO6709 via ffprobe
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import uuid
from pathlib import Path

from media_meta import VIDEO_EXTS, best_capture, format_capture_datetime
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

TRUSTED_DATE_SOURCES = {"exif", "quicktime"}


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def now_iso() -> str:
    import datetime as dt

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


def year_token(when, year_min: int, year_max: int) -> str:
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
    """Primary = erstes Still; sonst erstes Video (Timelapse-only Werke)."""
    members = work.get("members") or {}
    for role in ("stills", "videos", "framed"):
        items = members.get(role) or []
        if not items:
            continue
        items = sorted(items, key=lambda s: int(s.get("variant_index") or 0))
        rel = items[0].get("path")
        if not rel:
            continue
        p = Path(rel)
        if not p.is_absolute():
            p = root / p
        if p.is_file():
            return p
    return None


def rewrite_member_paths(work: dict, old_id: str, new_id: str) -> None:
    for role in ("stills", "framed", "videos"):
        for m in (work.get("members") or {}).get(role) or []:
            aid = m.get("asset_id") or ""
            path = m.get("path") or ""
            if aid == old_id or aid.startswith(f"{old_id}__"):
                m["asset_id"] = aid.replace(old_id, new_id, 1)
            if old_id in path:
                # flat ready/{id}.ext und Legacy ready/{id}/{id}.ext
                m["path"] = (
                    path.replace(f"/{old_id}/", f"/")
                    .replace(f"/{old_id}.", f"/{new_id}.")
                    .replace(f"/{old_id}__", f"/{new_id}__")
                    .replace(f"/{old_id}", f"/{new_id}")
                )
    # presentation.frontal_asset_id umschreiben
    pres = work.get("presentation") or {}
    fa = pres.get("frontal_asset_id") or ""
    if fa == old_id or fa.startswith(f"{old_id}__"):
        pres["frontal_asset_id"] = fa.replace(old_id, new_id, 1)
        work["presentation"] = pres


def remap_also_on(works: list[dict], id_map: dict[str, str]) -> None:
    """also_on-Pointer auf neue Sheet-/Werk-IDs umbiegen."""
    if not id_map:
        return
    for work in works:
        refs = work.get("also_on")
        if not refs:
            continue
        work["also_on"] = [id_map.get(r, r) for r in refs]


def rename_ready_tree(
    ready_root: Path,
    old_id: str,
    new_id: str,
    *,
    dry_run: bool,
    work_root: Path | None = None,
) -> list[str]:
    """Flat layout: work/ready/{id}.ext → work/ready/{new_id}.ext (inkl. __vN)."""
    log: list[str] = []
    ready_root.mkdir(parents=True, exist_ok=True)

    def _move_flat(src: Path, new_name: str) -> None:
        dest = ready_root / new_name
        if dry_run:
            return
        if dest.exists() and dest.resolve() != src.resolve():
            raise RuntimeError(f"Ziel existiert bereits: {dest}")
        shutil.move(str(src), str(dest))

    # 1) work/-Root → ready/ flat
    if work_root and work_root.is_dir():
        for p in sorted(work_root.iterdir()):
            if not p.is_file():
                continue
            stem = p.stem
            if stem != old_id and not stem.startswith(f"{old_id}__"):
                continue
            new_name = p.name.replace(old_id, new_id, 1)
            log.append(f"work/{p.name} → ready/{new_name}")
            _move_flat(p, new_name)

    # 2) Legacy-Unterordner ready/{old_id}/ → flat ready/{new_id}.*
    src_dir = ready_root / old_id
    if src_dir.is_dir():
        log.append(f"flatten dir {old_id}/ → ready/ flat")
        for p in sorted(src_dir.iterdir()):
            if not p.is_file():
                continue
            new_name = p.name.replace(old_id, new_id, 1)
            log.append(f"  {old_id}/{p.name} → {new_name}")
            _move_flat(p, new_name)
        if not dry_run:
            try:
                src_dir.rmdir()
            except OSError:
                pass

    # 3) Flat-Dateien ready/{old_id}* → ready/{new_id}*
    for p in sorted(ready_root.glob(f"{old_id}*")):
        if not p.is_file():
            continue
        new_name = p.name.replace(old_id, new_id, 1)
        if new_name == p.name:
            continue
        log.append(f"{p.name} → {new_name}")
        _move_flat(p, new_name)

    return log


def needs_reassign(work_id: str, *, force: bool) -> bool:
    if force:
        return not bool(FINAL_WV_RE.match(work_id))
    if FINAL_WV_RE.match(work_id):
        return False
    if AUTO_ID_RE.match(work_id):
        return False  # schon stabile Auto-ID
    return True


def apply_capture_fields(
    work: dict,
    capture: dict,
    *,
    year: str,
    date_src: str,
    prefix: str,
    uid: str,
    overwrite_date: bool = True,
) -> None:
    when = capture.get("datetime")
    cy = work.setdefault(
        "creation_year",
        {"value": None, "source": None, "confidence": None, "needs_review": True},
    )
    trusted = date_src in TRUSTED_DATE_SOURCES
    prev_src = cy.get("source")
    prev_trusted = prev_src in TRUSTED_DATE_SOURCES
    # Bei Meta-Refresh: mtime/container nicht über bestehende EXIF/QuickTime schreiben
    may_write_date = overwrite_date or trusted or not prev_trusted or cy.get("value") is None
    if when and year != "XXXX" and may_write_date:
        cy["value"] = int(year)
        cy["source"] = date_src
        cy["confidence"] = 0.9 if trusted else 0.5
        cy["needs_review"] = not trusted
    elif cy.get("value") is None:
        cy["needs_review"] = True

    cap = work.setdefault("capture", {})
    if when and may_write_date:
        cap["datetime"] = format_capture_datetime(when)
        cap["source"] = date_src
    loc = capture.get("location")
    if loc:
        cap["location"] = loc
    device = capture.get("device") or {}
    if device:
        cap["device"] = device
    cap["id_scheme"] = "artist_year_uid"
    cap["artist_prefix"] = prefix
    m = AUTO_ID_RE.match(work["work_id"])
    cap["content_uid"] = m.group("uid") if m else uid


def main() -> None:
    p = argparse.ArgumentParser(
        description="MH-{JAHR}-{UID} aus EXIF/QuickTime + Hash; Meta bleibt in catalog.json"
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
    id_map: dict[str, str] = {}

    for work in works:
        old_id = work.get("work_id") or ""
        if not old_id:
            continue
        if not needs_reassign(old_id, force=args.force):
            # Capture-Meta (Datum/GPS) trotzdem nachziehen, ohne Rename
            primary = primary_path(work, root)
            if primary is not None:
                paths = member_paths(work, root)
                capture = best_capture(paths or [primary])
                when = capture.get("datetime")
                date_src = capture.get("source") or "none"
                year = year_token(when, year_min, year_max)
                uid = AUTO_ID_RE.match(old_id).group("uid") if AUTO_ID_RE.match(old_id) else file_uid(primary, uid_len)
                apply_capture_fields(
                    work,
                    capture,
                    year=year,
                    date_src=date_src,
                    prefix=prefix,
                    uid=uid,
                    overwrite_date=False,
                )
                loc = capture.get("location") or {}
                if when or loc:
                    print(
                        f"  · meta {old_id}: {date_src}"
                        f"{', ' + format_capture_datetime(when) if when else ''}"
                        + (
                            f", GPS {loc.get('lat')},{loc.get('lon')}"
                            if loc.get("lat") is not None
                            else ""
                        )
                    )
                    changed += 1
                else:
                    skipped += 1
            else:
                skipped += 1
            continue

        primary = primary_path(work, root)
        if primary is None:
            print(f"  skip {old_id}: keine Primary-Datei")
            skipped += 1
            continue

        paths = member_paths(work, root)
        capture = best_capture(paths or [primary])
        when = capture.get("datetime")
        date_src = capture.get("source") or "none"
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

        if new_id != old_id:
            kind = "video" if primary.suffix.lower() in VIDEO_EXTS else "still"
            loc = capture.get("location") or {}
            gps_bit = (
                f", GPS {loc.get('lat')},{loc.get('lon')}"
                if loc.get("lat") is not None
                else ""
            )
            print(
                f"  · {old_id} → {new_id}  [{kind}] "
                f"(Jahr={year} via {date_src}"
                f"{', ' + when.date().isoformat() if when else ''}{gps_bit})"
            )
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
                print(f"  !! {old_id}: {exc}")
                continue
            used.discard(old_id)
            used.add(new_id)
            id_map[old_id] = new_id
            work["work_id"] = new_id
            rewrite_member_paths(work, old_id, new_id)
            prev = root / "derivatives" / "preview" / f"{old_id}.jpg"
            if prev.is_file() and not args.dry_run:
                prev.rename(prev.with_name(f"{new_id}.jpg"))

        apply_capture_fields(work, capture, year=year, date_src=date_src, prefix=prefix, uid=uid)

        cat = work.setdefault("catalog", {})
        if not cat.get("title") or cat.get("title") == old_id or CAMERA_OR_TEMP_RE.match(str(cat.get("title"))):
            cat.setdefault("title", "")
        cat.setdefault("language", "de")

        enr = work.setdefault("enrichment", {})
        enr["id_scheme"] = "MH-{year}-{uid}"
        enr["id_needs_review"] = year == "XXXX" or date_src not in TRUSTED_DATE_SOURCES
        enr["year_needs_review"] = year == "XXXX" or date_src not in TRUSTED_DATE_SOURCES
        note = (enr.get("notes") or "").strip()
        tag = "Auto-ID (Jahr+UID); Titel/Keywords/Ort nur in catalog.json"
        if tag not in note:
            enr["notes"] = f"{note}; {tag}".strip("; ").strip()

        changed += 1

    remap_also_on(works, id_map)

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
