"""Werkverzeichnis-IDs aus Legacy-Dateinamen (Site-/Inbox-Konvention)."""

from __future__ import annotations

import re
from dataclasses import dataclass

# MH_artcards-scan_2024_Vol02_woolhead01[_framed]
ARTC_RE = re.compile(
    r"^MH_artcards-scan_(?P<year>\d{4})_Vol(?P<vol>\d+)_(?P<body>.+?)(?:_framed)?$",
    re.IGNORECASE,
)
# MH_print_red-warrior01[_framed]
PRINT_RE = re.compile(
    r"^MH_print_(?P<body>.+?)(?:_framed)?$",
    re.IGNORECASE,
)
# ART_MH_2024_warrior_01a
ART_MH_RE = re.compile(
    r"^ART_MH_(?P<year>\d{4})_(?P<title>[A-Za-z0-9-]+)_(?P<nr>\d+)(?P<var>[A-Za-z])?$",
    re.IGNORECASE,
)
# martin-huemmecke_art-timelaps_5
TL_RE = re.compile(
    r"^(?:martin-)?huemmecke[_-]art[_-]timelaps?(?:e)?[_-]?(?P<nr>\d+)$",
    re.IGNORECASE,
)
PORTRAIT_RE = re.compile(r"^M?huemmecke_portrait$", re.IGNORECASE)
# Kamera: IMG_0659 / IMG_0659 (2) / IMG_0659__v2
VARIANT_RE = re.compile(
    r"^(?P<base>.+?)(?:\s*\((?P<paren>\d+)\)|__(?P<suf>v?\d+))$",
    re.IGNORECASE,
)
CAMERA_RE = re.compile(r"^(IMG|DSC|_DSC|DCIM)[_-]?\d+", re.IGNORECASE)
# Stabile Auto-ID aus assign_work_ids.py — beim Rebuild nicht zu MH-TEMP umbiegen
AUTO_ID_RE = re.compile(
    r"^MH-(?P<year>\d{4}|XXXX)-(?P<uid>[A-Z0-9]{6,12})$",
    re.IGNORECASE,
)
# Kanonische WV-ID mit Werkgruppe/Slug
FINAL_WV_RE = re.compile(
    r"^MH-\d{4}-(ARTC|PRINT|WQT|INNR|LETR|TL|MISC)(-V\d+)?-[a-z0-9-]+$",
    re.IGNORECASE,
)
TEMP_ID_RE = re.compile(r"^MH-TEMP-.+", re.IGNORECASE)

TITLE_NR_RE = re.compile(r"^(?P<title>.+?)(?P<nr>\d{1,3})$")


@dataclass(frozen=True)
class WorkRef:
    work_id: str
    year: int | None
    work_group: str
    volume: str | None  # Vol02
    slug: str
    number: str | None  # 01
    title: str
    year_source: str | None  # filename | None
    framed: bool = False
    variant_index: int = 0
    legacy_stem: str = ""
    parse_ok: bool = True
    notes: str = ""


def _slugify(text: str) -> str:
    text = text.strip().lower().replace("_", "-")
    text = re.sub(r"[^a-z0-9.-]+", "-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-.")
    return text


def _title_case(slug: str) -> str:
    parts = slug.replace("-", " ").split()
    return " ".join(p[:1].upper() + p[1:] for p in parts if p)


def _split_body(body: str) -> tuple[str, str | None]:
    """woolhead01 → (woolhead, 01); mindofwool → (mindofwool, None)."""
    body = body.strip().rstrip("_")
    m = TITLE_NR_RE.match(body)
    if not m:
        return body, None
    title = m.group("title").rstrip("-_")
    nr = m.group("nr")
    # Avoid treating lone numbers as title-less; keep short alphabetic titles
    if not title or not re.search(r"[A-Za-z]", title):
        return body, None
    return title, nr.zfill(2) if len(nr) <= 2 else nr


def build_work_id(
    *,
    year: int | None,
    work_group: str,
    volume: str | None,
    slug: str,
    number: str | None,
) -> str:
    parts = ["MH"]
    if year is not None:
        parts.append(str(year))
    parts.append(work_group)
    if volume:
        # Vol02 → V02
        vol_digits = re.sub(r"\D", "", volume)
        parts.append(f"V{vol_digits.zfill(2)}" if vol_digits else volume)
    parts.append(slug)
    if number:
        parts.append(number)
    return "-".join(parts)


def _strip_variant(stem: str) -> tuple[str, int]:
    m = VARIANT_RE.match(stem)
    if not m:
        return stem, 0
    raw = m.group("paren") or m.group("suf") or "0"
    raw = raw.lstrip("vV")
    try:
        idx = int(raw)
    except ValueError:
        idx = 0
    return m.group("base").strip(), max(idx, 0)


def parse_legacy_stem(stem: str) -> WorkRef:
    """Parse a filename stem (no extension) into a WorkRef."""
    raw = stem.strip()
    framed = raw.lower().endswith("_framed")
    base = raw[: -len("_framed")] if framed else raw
    base, variant_index = _strip_variant(base)

    # Kamera-Roll vor Legacy-Artcards (IMG_0659 …)
    if CAMERA_RE.match(base):
        work_id = re.sub(r"[^A-Za-z0-9._-]+", "-", base).strip("-._")
        return WorkRef(
            work_id=work_id,
            year=None,
            work_group="CAM",
            volume=None,
            slug=_slugify(base),
            number=None,
            title=work_id,
            year_source=None,
            framed=framed,
            variant_index=variant_index,
            legacy_stem=raw,
            parse_ok=True,
            notes="Kamera-Batch — Jahr/Technik/WV-Rename nachpflegen",
        )

    # Bereits stabile Katalog-IDs (nach assign_work_ids) unverändert lassen
    auto = AUTO_ID_RE.match(base)
    if auto:
        year_tok = auto.group("year").upper()
        year = None if year_tok == "XXXX" else int(year_tok)
        return WorkRef(
            work_id=f"MH-{year_tok}-{auto.group('uid').upper()}",
            year=year,
            work_group="AUTO",
            volume=None,
            slug=auto.group("uid").lower(),
            number=None,
            title="",
            year_source="filename" if year is not None else None,
            framed=framed,
            variant_index=variant_index,
            legacy_stem=raw,
            parse_ok=True,
            notes="Auto-ID MH-{Jahr}-{UID} — Titel nur in catalog.json",
        )

    if FINAL_WV_RE.match(base):
        return WorkRef(
            work_id=base,
            year=None,
            work_group="WV",
            volume=None,
            slug=_slugify(base),
            number=None,
            title="",
            year_source=None,
            framed=framed,
            variant_index=variant_index,
            legacy_stem=raw,
            parse_ok=True,
            notes="WV-ID aus Dateiname",
        )

    if TEMP_ID_RE.match(base):
        return WorkRef(
            work_id=base,
            year=None,
            work_group="MISC",
            volume=None,
            slug=_slugify(base),
            number=None,
            title=_title_case(_slugify(base)),
            year_source=None,
            framed=framed,
            variant_index=variant_index,
            legacy_stem=raw,
            parse_ok=False,
            notes="Interim MH-TEMP — assign_work_ids.py nachziehen",
        )

    m = ARTC_RE.match(base if not framed else raw)
    if not m:
        # try with framed already stripped
        m = ARTC_RE.match(base + ("_framed" if framed else ""))
    if m:
        year = int(m.group("year"))
        vol_n = int(m.group("vol"))
        volume = f"Vol{vol_n:02d}"
        title_raw, number = _split_body(m.group("body"))
        slug = _slugify(title_raw)
        work_id = build_work_id(
            year=year, work_group="ARTC", volume=volume, slug=slug, number=number
        )
        return WorkRef(
            work_id=work_id,
            year=year,
            work_group="ARTC",
            volume=volume,
            slug=slug,
            number=number,
            title=_title_case(slug),
            year_source="filename",
            framed=framed,
            variant_index=variant_index,
            legacy_stem=raw,
        )

    m = PRINT_RE.match(raw) if framed else PRINT_RE.match(base)
    if m is None and framed:
        m = PRINT_RE.match(base)
    if m:
        title_raw, number = _split_body(m.group("body"))
        slug = _slugify(title_raw)
        # Jahr oft nicht im Print-Namen → ID ohne Jahr, Jahr nur im Sidecar
        work_id = "-".join(p for p in ["MH", "PRINT", slug, number] if p)
        return WorkRef(
            work_id=work_id,
            year=None,
            work_group="PRINT",
            volume=None,
            slug=slug,
            number=number,
            title=_title_case(slug),
            year_source=None,
            framed=framed,
            variant_index=variant_index,
            legacy_stem=raw,
            notes="creation_year fehlt im Dateinamen — Sidecar nachpflegen",
        )

    m = ART_MH_RE.match(base)
    if m:
        year = int(m.group("year"))
        slug = _slugify(m.group("title"))
        number = m.group("nr").zfill(2)
        var = (m.group("var") or "").lower()
        work_id = build_work_id(
            year=year, work_group="PRINT", volume=None, slug=slug, number=number
        )
        note = f"variant_letter={var}" if var else ""
        return WorkRef(
            work_id=work_id,
            year=year,
            work_group="PRINT",
            volume=None,
            slug=slug,
            number=number,
            title=_title_case(slug),
            year_source="filename",
            framed=framed,
            variant_index=variant_index,
            legacy_stem=raw,
            notes=note,
        )

    m = TL_RE.match(base)
    if m:
        nr = m.group("nr").zfill(2)
        slug = "studio"
        work_id = f"MH-TL-studio-{nr}"
        return WorkRef(
            work_id=work_id,
            year=None,
            work_group="TL",
            volume=None,
            slug=slug,
            number=nr,
            title=f"Studio Timelapse {nr}",
            year_source=None,
            framed=False,
            legacy_stem=raw,
            notes="Timelapse — Werk-Verknüpfung nachpflegen",
        )

    if PORTRAIT_RE.match(base):
        return WorkRef(
            work_id="MH-MISC-portrait",
            year=None,
            work_group="MISC",
            volume=None,
            slug="portrait",
            number=None,
            title="Portrait",
            year_source=None,
            framed=False,
            legacy_stem=raw,
            notes="Porträt, kein Werkkatalog-Eintrag",
        )

    slug = _slugify(base) or "unknown"
    return WorkRef(
        work_id=f"MH-TEMP-{slug[:80]}",
        year=None,
        work_group="MISC",
        volume=None,
        slug=slug,
        number=None,
        title=_title_case(slug),
        year_source=None,
        framed=framed,
        variant_index=variant_index,
        legacy_stem=raw,
        parse_ok=False,
        notes="unbekanntes Namensschema — Review",
    )


def parse_legacy_path(path_name: str) -> WorkRef:
    stem = path_name.rsplit(".", 1)[0] if "." in path_name else path_name
    return parse_legacy_stem(stem)
