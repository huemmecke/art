#!/usr/bin/env python3
"""Sinnvolle Interim-IDs aus Vision-Metadaten: IMG_* → MH-TEMP-{slug} (+ Dateien in work/ready/)."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import sys
import uuid
from pathlib import Path

from paths import data_root, load_pipeline_config

CAMERA_ID_RE = re.compile(r"^(IMG|DSC|_DSC|DCIM)[_-]?\d+", re.I)
TEMP_ID_RE = re.compile(r"^MH-TEMP-", re.I)
GOOD_TEMP_RE = re.compile(r"^MH-TEMP-(artc|print|misc)-[a-z0-9-]{3,}", re.I)
PROMPT_ECHO_RE = re.compile(
    r"1-2 deutsche|Saetze zu Motiv|Sätze zu Motiv|stichwort\d*|Motiv Material Stil|"
    r"Zwei saubere deutsche|Kurzer Werktitel|^motiv$|^technik$|^stil$",
    re.I,
)
BAD_TOKEN_RE = re.compile(
    r"^(stichwort\d*|keyword\d*|motiv|technik|stil|a|b|c|d|e|null|none)$",
    re.I,
)
UMLAUT = str.maketrans(
    {
        "ä": "ae",
        "ö": "oe",
        "ü": "ue",
        "ß": "ss",
        "Ä": "ae",
        "Ö": "oe",
        "Ü": "ue",
    }
)
STOP = {
    "ein",
    "eine",
    "einer",
    "eines",
    "der",
    "die",
    "das",
    "und",
    "mit",
    "von",
    "zu",
    "im",
    "in",
    "auf",
    "aus",
    "den",
    "dem",
    "des",
    "ist",
    "sind",
    "kunstwerk",
    "bild",
    "zeichnung",
    "gemälde",
    "abstraktes",
    "abstrakte",
    "stilisiertes",
    "stilisierte",
    "farbenfrohiges",
    "farbenfrohes",
    "einfaches",
}


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def now_iso() -> str:
    return dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


def slugify(text: str, *, max_len: int = 48) -> str:
    text = (text or "").translate(UMLAUT).lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-")
    return (text[:max_len].rstrip("-") or "werk")


def guess_work_group(text: str, keywords: list[str]) -> str:
    blob = f"{text} {' '.join(keywords)}".lower()
    if any(k in blob for k in ("kraft", "karton", "artcard", "aquarell", "papier")):
        return "ARTC"
    if any(k in blob for k in ("print", "serie", "warrior", "linoldruck")):
        return "PRINT"
    if any(k in blob for k in ("meer", "wal", "boot", "hai", "welle")):
        return "ARTC"
    return "MISC"


def looks_like_echo(desc: str) -> bool:
    return bool(PROMPT_ECHO_RE.search(desc or ""))


def clean_keywords(raw: list | None) -> list[str]:
    out: list[str] = []
    for k in raw or []:
        k = str(k).strip()
        if len(k) < 3 or k.lower() in STOP or BAD_TOKEN_RE.match(k) or looks_like_echo(k):
            continue
        out.append(k)
    return out


def title_from_description(desc: str) -> str | None:
    if looks_like_echo(desc) or len(desc) < 12:
        return None
    sentence = re.split(r"[.!?]", desc)[0]
    words = [
        w
        for w in re.findall(r"[A-Za-zÄÖÜäöüß0-9-]+", sentence)
        if w.lower() not in STOP and len(w) > 2 and not BAD_TOKEN_RE.match(w)
    ]
    if len(words) >= 2:
        return " ".join(words[:4])
    return None


def propose_title(work: dict) -> str | None:
    cat = work.get("catalog") or {}
    title = (cat.get("title") or "").strip()
    wid = work.get("work_id") or ""
    if (
        title
        and title != wid
        and not CAMERA_ID_RE.match(title)
        and not looks_like_echo(title)
        and "stichwort" not in title.lower()
        and not title.startswith("MH-")
    ):
        return title
    kws = clean_keywords(cat.get("keywords"))
    # Keywords nur wenn mindestens 2 echte Tokens
    if len(kws) >= 2:
        return " ".join(kws[:3])
    desc = (cat.get("description") or "").strip()
    return title_from_description(desc)


def propose_new_id(work: dict, used: set[str]) -> tuple[str, str, str] | None:
    """Returns (new_id, slug, work_group) or None."""
    wid = work.get("work_id") or ""
    # finale WV-ID (mit Jahr) nicht anfassen
    if re.match(r"^MH-\d{4}-", wid):
        return None

    title = propose_title(work)
    if not title:
        return None
    cat = work.get("catalog") or {}
    kws = list(cat.get("keywords") or [])
    desc = cat.get("description") or ""
    wg = (cat.get("work_group") or "").upper()
    if wg not in {"ARTC", "PRINT", "WQT", "INNR", "LETR", "TL", "MISC"}:
        wg = guess_work_group(f"{title} {desc}", [str(k) for k in kws])
    slug = slugify(title)
    # Interim ohne Jahr — Jahr später nachpflegen → dann MH-{JAHR}-{WG}-…
    base = f"MH-TEMP-{wg.lower()}-{slug}"
    new_id = base
    n = 2
    while new_id in used:
        new_id = f"{base}-{n:02d}"
        n += 1
    return new_id, slug, wg


def rewrite_member_paths(work: dict, old_id: str, new_id: str) -> None:
    for role in ("stills", "framed", "videos"):
        for m in (work.get("members") or {}).get(role) or []:
            aid = m.get("asset_id") or ""
            path = m.get("path") or ""
            if aid == old_id or aid.startswith(f"{old_id}__"):
                m["asset_id"] = aid.replace(old_id, new_id, 1)
            if old_id in path:
                m["path"] = path.replace(f"/{old_id}/", f"/{new_id}/").replace(
                    f"/{old_id}.", f"/{new_id}."
                ).replace(f"/{old_id}__", f"/{new_id}__")


def rename_ready_tree(ready_root: Path, old_id: str, new_id: str, *, dry_run: bool) -> list[str]:
    """Benennt Ordner + Dateien unter work/ready um."""
    log: list[str] = []
    src_dir = ready_root / old_id
    dst_dir = ready_root / new_id
    if not src_dir.is_dir():
        # flat files?
        for p in ready_root.glob(f"{old_id}*"):
            if p.is_file():
                new_name = p.name.replace(old_id, new_id, 1)
                dest = ready_root / new_name
                log.append(f"{p.name} → {new_name}")
                if not dry_run:
                    p.rename(dest)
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
    for p in sorted(dst_dir.iterdir()):
        if not p.is_file():
            continue
        if old_id not in p.name:
            continue
        new_name = p.name.replace(old_id, new_id, 1)
        p.rename(p.with_name(new_name))
        log.append(f"  {p.name} → {new_name}")
    return log


def main() -> None:
    p = argparse.ArgumentParser(
        description="IMG_*/MH-TEMP → sinnvolle MH-TEMP-{wg}-{slug} aus Vision-Text"
    )
    p.add_argument("--config", type=Path, default=None)
    p.add_argument("--catalog", type=Path, default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--force", action="store_true", help="Auch bestehende MH-TEMP neu ableiten")
    args = p.parse_args()

    cfg = load_pipeline_config(args.config)
    root = data_root(cfg)
    catalog_path = args.catalog or (root / "catalog.json")
    if not catalog_path.is_file():
        die(f"catalog.json fehlt: {catalog_path}")

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    works = catalog.get("works") or []
    ready_root = root / "work" / "ready"
    used = {w.get("work_id") for w in works if w.get("work_id")}

    print(f"Apply vision IDs run {uuid.uuid4().hex[:8]}")
    print(f"  catalog: {catalog_path}")
    print(f"  ready:   {ready_root}")
    changed = 0
    skipped = 0

    for work in works:
        old_id = work.get("work_id") or ""
        if not old_id:
            continue
        if re.match(r"^MH-\d{4}-", old_id):
            skipped += 1
            continue
        if GOOD_TEMP_RE.match(old_id) and not args.force:
            skipped += 1
            continue
        proposal = propose_new_id(work, used - {old_id})
        if not proposal:
            print(f"  skip {old_id}: keine brauchbare Vision-Basis")
            skipped += 1
            continue
        new_id, slug, wg = proposal
        if new_id == old_id:
            skipped += 1
            continue
        print(f"  · {old_id} → {new_id}")
        try:
            logs = rename_ready_tree(ready_root, old_id, new_id, dry_run=args.dry_run)
            for line in logs:
                print(f"    {line}")
        except Exception as exc:
            print(f"  !! rename fehlgeschlagen {old_id}: {exc}")
            continue

        used.discard(old_id)
        used.add(new_id)
        work["work_id"] = new_id
        cat = work.setdefault("catalog", {})
        cat["title"] = cat.get("title") if cat.get("title") and cat["title"] != old_id else slug.replace("-", " ").title()
        cat["slug"] = slug
        cat["work_group"] = wg
        rewrite_member_paths(work, old_id, new_id)
        enr = work.setdefault("enrichment", {})
        enr["id_from_vision"] = True
        enr["id_needs_review"] = True
        note = (enr.get("notes") or "").strip()
        tag = "WV-ID aus Vision (Interim MH-TEMP) — Jahr/Vol prüfen"
        if tag not in note:
            enr["notes"] = f"{note}; {tag}".strip("; ").strip()
        # Preview umbenennen falls vorhanden
        prev = root / "derivatives" / "preview" / f"{old_id}.jpg"
        if prev.is_file() and not args.dry_run:
            prev.rename(prev.with_name(f"{new_id}.jpg"))
        changed += 1

    if changed and not args.dry_run:
        catalog["updated_at"] = now_iso()
        catalog["work_count"] = len(works)
        catalog_path.write_text(
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"  geschrieben: {catalog_path}")

    print(f"Fertig: {changed} umbenannt, {skipped} übersprungen")
    if args.dry_run:
        print("  (dry-run — nichts geschrieben)")


if __name__ == "__main__":
    main()
