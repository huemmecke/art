#!/usr/bin/env python3
"""Lokale Vision-Anreicherung: Preview → MLX Qwen2.5-VL → description/keywords in catalog.json."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import uuid
from pathlib import Path

from paths import data_root, load_pipeline_config

PROMPT_DE = """Du katalogisierst ein Kunstwerk fuer ein Atelier-Archiv.
Nur Deutsch. Kein Chinesisch. Keine Platzhalter-Woerter.
Antworte NUR mit einem JSON-Objekt (kein Markdown).
Pflichtfelder:
- title: konkreter Motivname, 2-5 Woerter (z.B. "Hase mit rotem Hut")
- description: genau 2 deutsche Saetze zum sichtbaren Motiv
- keywords: 3-6 konkrete Woerter aus dem Bild (keine Generika)
- technique: z.B. Aquarell, Tusche, Collage — oder null
- work_group: ARTC bei Kraftkarton/Papier, sonst PRINT oder MISC
Keine Spekulation zu Kuenstlername oder Preis."""

PROMPT_RETRY = """Gib auf Deutsch:
Titel: <2-5 Woerter Motiv>
Beschreibung: <genau 2 Saetze>
Stichworte: a, b, c, d, e
Gruppe: ARTC oder PRINT oder MISC
Nur Deutsch. Kein Chinesisch. Kein JSON."""

CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")
PROMPT_ECHO_RE = re.compile(
    r"1-2 deutsche|Saetze zu Motiv|Sätze zu Motiv|stichwort\d*|Motiv Material Stil|"
    r"Zwei saubere deutsche|Kurzer Werktitel|^motiv$|^technik$|^stil$",
    re.I,
)
BAD_KW_RE = re.compile(r"^(stichwort\d*|keyword\d*|motiv|technik|stil|a|b|c|d|e)$", re.I)


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def now_iso() -> str:
    return dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


DEFAULT_VLM_REPO = "mlx-community/Qwen2.5-VL-3B-Instruct-4bit"
ALT_VLM_7B = "mlx-community/Qwen2.5-VL-7B-Instruct-4bit"


def resolve_model_dir(cfg: dict) -> Path:
    """Wählt lokales MLX-Modell. Default/Preferenz: 3B (32 GB-Mini)."""
    vision = cfg.get("vision") or {}
    root = Path(
        os.path.expanduser(
            os.environ.get("CATALOG_MODEL_ROOT")
            or vision.get("model_root")
            or "~/CatalogModels"
        )
    ).resolve()
    env_repo = os.environ.get("CATALOG_VLM_REPO", "").strip()
    cfg_repo = (vision.get("repo") or "").strip()
    repo = env_repo or cfg_repo or DEFAULT_VLM_REPO

    def local_for(r: str) -> Path:
        return root / r.replace("/", "__")

    # Explizit gesetzt → respektieren
    if env_repo:
        p = local_for(env_repo)
        return p if p.is_dir() else Path(env_repo)

    # Alte pipeline.yaml mit 7B: wenn 3B lokal da ist, lieber 3B (OOM-Schutz)
    three = local_for(DEFAULT_VLM_REPO)
    seven = local_for(ALT_VLM_7B)
    if "7B" in repo and three.is_dir():
        print(f"  !! Config will 7B, nutze vorhandenes 3B: {three.name}")
        return three
    if three.is_dir() and (repo.endswith("3B-Instruct-4bit") or not local_for(repo).is_dir()):
        return three
    chosen = local_for(repo)
    if chosen.is_dir():
        return chosen
    if three.is_dir():
        return three
    if seven.is_dir():
        print(f"  !! nur 7B gefunden — speicherintensiv: {seven.name}")
        return seven
    return Path(repo)


def write_preview(src: Path, dest: Path, max_side: int) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        from PIL import Image

        try:
            import pillow_heif

            pillow_heif.register_heif_opener()
        except ImportError:
            pass
        with Image.open(src) as im:
            im = im.convert("RGB")
            w, h = im.size
            scale = max_side / max(w, h)
            if scale < 1.0:
                im = im.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
            im.save(dest, format="JPEG", quality=88, optimize=True)
        return dest
    except Exception as exc:
        # OpenCV-Fallback
        try:
            import cv2
            import numpy as np

            data = np.fromfile(str(src), dtype=np.uint8)
            img = cv2.imdecode(data, cv2.IMREAD_COLOR)
            if img is None:
                raise RuntimeError(f"nicht lesbar: {src}") from exc
            h, w = img.shape[:2]
            scale = max_side / max(h, w)
            if scale < 1.0:
                img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
            ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
            if not ok:
                raise RuntimeError("jpeg encode failed")
            dest.write_bytes(buf.tobytes())
            return dest
        except Exception as exc2:
            raise RuntimeError(f"Preview fehlgeschlagen für {src.name}: {exc2}") from exc2


def scrub_cjk(text: str) -> str:
    text = CJK_RE.sub(" ", text or "")
    return re.sub(r"\s+", " ", text).strip()


def extract_json(text: str) -> dict:
    text = (text or "").strip()
    if not text:
        return {}
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S | re.I)
    if fence:
        text = fence.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            text = text[start : end + 1]
    # häufig: trailing commas / single quotes
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        fixed = text.replace("'", '"')
        fixed = re.sub(r",\s*}", "}", fixed)
        fixed = re.sub(r",\s*]", "]", fixed)
        try:
            data = json.loads(fixed)
        except json.JSONDecodeError:
            return {}
    return data if isinstance(data, dict) else {}


def normalize_result(raw: dict) -> dict:
    desc = raw.get("description") or raw.get("beschreibung") or ""
    if isinstance(desc, list):
        desc = " ".join(str(x) for x in desc)
    desc = scrub_cjk(str(desc).strip())
    if PROMPT_ECHO_RE.search(desc):
        desc = ""
    title = scrub_cjk(str(raw.get("title") or raw.get("titel") or "").strip())
    if PROMPT_ECHO_RE.search(title) or title.lower() in {"kurzer werktitel", "titel"}:
        title = ""
    kws = raw.get("keywords") or raw.get("stichworte") or []
    if isinstance(kws, str):
        kws = [k.strip() for k in re.split(r"[,;|/]", kws) if k.strip()]
    elif isinstance(kws, list):
        kws = [str(k).strip() for k in kws if str(k).strip()]
    else:
        kws = []
    seen = set()
    clean = []
    for k in kws:
        k = scrub_cjk(k)
        if not k or PROMPT_ECHO_RE.search(k) or BAD_KW_RE.match(k):
            continue
        key = k.lower()
        if key in seen:
            continue
        seen.add(key)
        clean.append(k)
        if len(clean) >= 12:
            break
    tech = raw.get("technique") or raw.get("technik")
    if tech is not None:
        tech = scrub_cjk(str(tech).strip()) or None
        if tech and tech.lower() in {"null", "none", "unbekannt", "-"}:
            tech = None
    wg = scrub_cjk(str(raw.get("work_group") or raw.get("gruppe") or "").strip()).upper()
    if wg not in {"ARTC", "PRINT", "WQT", "INNR", "LETR", "TL", "MISC"}:
        wg = ""
    return {
        "title": title,
        "description": desc,
        "keywords": clean,
        "technique": tech,
        "work_group": wg or None,
    }


def parse_plain_text(text: str) -> dict:
    """Fallback wenn kein JSON kommt."""
    raw = scrub_cjk(text)
    raw = re.sub(r"```.*?```", " ", raw, flags=re.S).strip()
    empty = {
        "title": "",
        "description": "",
        "keywords": [],
        "technique": None,
        "work_group": None,
    }
    if not raw or len(raw) < 12 or PROMPT_ECHO_RE.search(raw):
        return empty
    title = ""
    mt = re.search(r"(?i)^titel\s*:\s*(.+)$", raw, re.M)
    if mt:
        title = scrub_cjk(mt.group(1))
        raw = (raw[: mt.start()] + raw[mt.end() :]).strip()
    wg = None
    mg = re.search(r"(?i)^gruppe\s*:\s*(\w+)$", raw, re.M)
    if mg:
        g = mg.group(1).upper()
        wg = g if g in {"ARTC", "PRINT", "MISC", "WQT", "INNR", "LETR", "TL"} else None
        raw = (raw[: mg.start()] + raw[mg.end() :]).strip()
    kws: list[str] = []
    m = re.search(r"(?i)(?:stichworte?|keywords)\s*:\s*(.+)$", raw, re.M)
    if m:
        kws = [scrub_cjk(x) for x in re.split(r"[,;/]", m.group(1)) if scrub_cjk(x)]
        raw = raw[: m.start()].strip()
    mb = re.search(r"(?i)^beschreibung\s*:\s*(.+)$", raw, re.M | re.S)
    if mb:
        raw = scrub_cjk(mb.group(1))
    parts = re.split(r"(?<=[.!?])\s+", raw)
    desc = " ".join(parts[:2]).strip()
    if len(desc) < 12:
        desc = raw[:400].strip()
    if PROMPT_ECHO_RE.search(desc):
        desc = ""
    return {
        "title": title,
        "description": desc,
        "keywords": kws[:8],
        "technique": None,
        "work_group": wg,
    }


def parse_model_output(text: str) -> dict:
    data = normalize_result(extract_json(text))
    if data.get("description"):
        return data
    return parse_plain_text(text)


def primary_still_path(work: dict, root: Path) -> Path | None:
    stills = (work.get("members") or {}).get("stills") or []
    if not stills:
        return None
    stills_sorted = sorted(stills, key=lambda s: int(s.get("variant_index") or 0))
    rel = stills_sorted[0].get("path")
    if not rel:
        return None
    p = Path(rel)
    if not p.is_absolute():
        p = root / p
    return p if p.is_file() else None


def needs_vision(work: dict, *, force: bool) -> bool:
    if force:
        return True
    cat = work.get("catalog") or {}
    desc = (cat.get("description") or "").strip()
    kws = [str(k) for k in (cat.get("keywords") or [])]
    if desc and PROMPT_ECHO_RE.search(desc):
        return True
    if any(BAD_KW_RE.match(k) or PROMPT_ECHO_RE.search(k) for k in kws):
        return True
    if "stichwort" in (work.get("work_id") or "").lower():
        return True
    good_kws = [k for k in kws if k and not BAD_KW_RE.match(k)]
    if desc and good_kws:
        return False
    models = work.get("models") or {}
    if models.get("vision") and models.get("processed_at") and desc and good_kws:
        return False
    if desc and not good_kws:
        # Beschreibung ohne brauchbare Keywords → nochmal
        return True
    return True


class VisionEngine:
    def __init__(self, model_path: str | Path, max_tokens: int = 256) -> None:
        self.model_path = str(model_path)
        self.max_tokens = max_tokens
        self.model = None
        self.processor = None
        self.config = None
        self.label = Path(self.model_path).name

    def load(self) -> None:
        try:
            from mlx_vlm import load
            from mlx_vlm.utils import load_config
        except ImportError:
            die(
                "mlx_vlm fehlt. Auf dem Mac: source catalog/.venv/bin/activate && "
                "pip install mlx mlx-vlm  (oder bootstrap_mac.sh)"
            )
        print(f"  model: {self.model_path}")
        self.model, self.processor = load(self.model_path)
        try:
            self.config = load_config(self.model_path)
        except Exception:
            self.config = getattr(self.model, "config", None)

    def describe(self, image_path: Path) -> dict:
        from mlx_vlm.prompt_utils import apply_chat_template

        formatted = apply_chat_template(
            self.processor, self.config, PROMPT_DE, num_images=1
        )
        text = self._generate(formatted, image_path)
        result = parse_model_output(text)
        if result.get("description"):
            return result
        # zweiter Versuch: schlichter deutscher Prompt
        formatted2 = apply_chat_template(
            self.processor, self.config, PROMPT_RETRY, num_images=1
        )
        text2 = self._generate(formatted2, image_path)
        result2 = parse_model_output(text2)
        if not result2.get("description") and text2.strip():
            # letzte Chance: Rohtext (gesäubert) als description
            fallback = scrub_cjk(text2.strip())[:500]
            if len(fallback) >= 12:
                result2 = {
                    "description": fallback,
                    "keywords": result2.get("keywords") or [],
                    "technique": None,
                }
        if not result2.get("description"):
            snippet = (text or text2 or "")[:160].replace("\n", " ")
            raise RuntimeError(f"leere description vom Modell (roh: {snippet!r})")
        return result2

    def _generate(self, formatted: str, image_path: Path) -> str:
        from mlx_vlm import generate

        img = str(image_path)
        attempts = [
            lambda: generate(
                self.model,
                self.processor,
                formatted,
                image=[img],
                max_tokens=self.max_tokens,
                temperature=0.0,
                verbose=False,
            ),
            lambda: generate(
                self.model,
                self.processor,
                formatted,
                [img],
                max_tokens=self.max_tokens,
                verbose=False,
            ),
            lambda: generate(
                self.model,
                self.processor,
                formatted,
                img,
                max_tokens=self.max_tokens,
                verbose=False,
            ),
        ]
        last_err: Exception | None = None
        out = None
        for fn in attempts:
            try:
                out = fn()
                break
            except TypeError as exc:
                last_err = exc
                continue
        if out is None:
            raise RuntimeError(f"mlx_vlm.generate API mismatch: {last_err}")
        if hasattr(out, "text"):
            text = str(out.text)
        elif isinstance(out, tuple) and out:
            text = str(out[0])
        else:
            text = str(out)
        try:
            import mlx.core as mx

            mx.clear_cache()
        except Exception:
            pass
        return text


def mock_describe(work: dict) -> dict:
    wid = work.get("work_id") or "Werk"
    return {
        "title": f"Mock {wid}",
        "description": f"Automatische Platzhalter-Beschreibung für {wid} (Mock, kein VLM).",
        "keywords": ["mock", "katalog", wid.lower()],
        "technique": None,
        "work_group": "MISC",
    }


def apply_enrichment(work: dict, result: dict, *, model_label: str) -> None:
    cat = work.setdefault("catalog", {})
    if result.get("title"):
        cat["title"] = result["title"]
    if result.get("description"):
        cat["description"] = result["description"]
    if result.get("keywords"):
        cat["keywords"] = result["keywords"]
    if result.get("work_group"):
        cat["work_group"] = result["work_group"]
    cat.setdefault("language", "de")

    tech = result.get("technique")
    if tech:
        slot = work.setdefault(
            "technique",
            {"value": None, "source": None, "needs_review": True},
        )
        if slot.get("value") in (None, ""):
            slot["value"] = tech
            slot["source"] = "vision"
            slot["needs_review"] = True

    work.setdefault("models", {})
    work["models"]["vision"] = model_label
    work["models"]["processed_at"] = now_iso()

    enr = work.setdefault("enrichment", {})
    enr["vision_needs_review"] = True
    notes = (enr.get("notes") or "").strip()
    tag = "Vision-Beschreibung prüfen"
    if tag not in notes:
        enr["notes"] = f"{notes}; {tag}".strip("; ").strip()


def main() -> None:
    p = argparse.ArgumentParser(
        description="MLX Qwen2.5-VL: description/keywords in catalog.json"
    )
    p.add_argument("--config", type=Path, default=None)
    p.add_argument("--catalog", type=Path, default=None, help="Pfad zu catalog.json")
    p.add_argument("--force", action="store_true", help="Auch befüllte Werke neu beschreiben")
    p.add_argument("--limit", type=int, default=0, help="Max. Werke (0=alle)")
    p.add_argument("--work-id", action="append", default=[], help="Nur diese work_id(s)")
    p.add_argument("--mock", action="store_true", help="Ohne MLX (für Tests)")
    p.add_argument(
        "--require",
        action="store_true",
        help="Fehler wenn Modell/MLX fehlen (sonst überspringen)",
    )
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    cfg = load_pipeline_config(args.config)
    vision_cfg = cfg.get("vision") or {}
    root = data_root(cfg)
    catalog_path = args.catalog or (root / "catalog.json")
    if not catalog_path.is_file():
        die(f"catalog.json fehlt: {catalog_path}")

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    works = catalog.get("works") or []
    if not works:
        die("Keine Werke in catalog.json")

    max_side = int(vision_cfg.get("preview_max_side") or 1536)
    max_tokens = int(vision_cfg.get("max_tokens") or 256)
    preview_dir = root / "derivatives" / "preview"
    preview_dir.mkdir(parents=True, exist_ok=True)

    selected = []
    for w in works:
        wid = w.get("work_id")
        if args.work_id and wid not in args.work_id:
            continue
        if not needs_vision(w, force=args.force):
            continue
        selected.append(w)
    if args.limit and args.limit > 0:
        selected = selected[: args.limit]

    print(f"Vision enrich run {uuid.uuid4().hex[:8]}")
    print(f"  catalog: {catalog_path}")
    print(f"  candidates: {len(selected)} / {len(works)}")

    if not selected:
        print("  nichts zu tun (alle schon befüllt; --force zum Neu-Lauf)")
        return

    engine: VisionEngine | None = None
    model_label = "mock"
    if args.mock:
        print("  mode: mock")
    else:
        model_dir = resolve_model_dir(cfg)
        local_ok = Path(model_dir).is_dir()
        try:
            import mlx  # noqa: F401
            import mlx_vlm  # noqa: F401
        except ImportError:
            msg = "MLX/mlx_vlm nicht installiert — Vision übersprungen"
            if args.require:
                die(msg)
            print(f"  !! {msg}")
            print("     bootstrap: ./catalog/scripts/bootstrap_mac.sh --with-model")
            return
        if not local_ok and not str(model_dir).startswith("mlx-community/"):
            msg = f"Modellordner fehlt: {model_dir}"
            if args.require:
                die(msg)
            print(f"  !! {msg}")
            print("     bootstrap: ./catalog/scripts/bootstrap_mac.sh --with-model")
            return
        engine = VisionEngine(
            model_dir if local_ok else str(model_dir), max_tokens=max_tokens
        )
        if not args.dry_run:
            engine.load()
        model_label = engine.label

    report = {
        "run_id": uuid.uuid4().hex[:12],
        "started_at": now_iso(),
        "catalog": str(catalog_path),
        "model": model_label,
        "ok": [],
        "skip": [],
        "error": [],
    }

    for work in selected:
        wid = work.get("work_id") or "?"
        src = primary_still_path(work, root)
        if src is None:
            print(f"  skip {wid}: kein Still")
            report["skip"].append({"work_id": wid, "reason": "no_still"})
            continue
        try:
            preview = preview_dir / f"{wid}.jpg"
            if args.mock:
                result = mock_describe(work)
            elif args.dry_run:
                result = {
                    "description": f"(dry-run) {wid}",
                    "keywords": ["dry-run"],
                    "technique": None,
                }
            else:
                write_preview(src, preview, max_side)
                assert engine is not None
                result = engine.describe(preview)
            if not result.get("description"):
                raise RuntimeError("leere description nach Parse/Retry")
            print(
                f"  · {wid}: {result['description'][:80]}"
                f"{'…' if len(result['description']) > 80 else ''}"
            )
            if not args.dry_run:
                apply_enrichment(work, result, model_label=model_label)
            report["ok"].append(
                {
                    "work_id": wid,
                    "preview": str(preview.relative_to(root)) if preview.exists() else None,
                    "keywords": result.get("keywords") or [],
                    "technique": result.get("technique"),
                }
            )
        except Exception as exc:
            print(f"  !! {wid}: {exc}")
            report["error"].append({"work_id": wid, "error": str(exc)})

    report["finished_at"] = now_iso()
    report["counts"] = {
        "ok": len(report["ok"]),
        "skip": len(report["skip"]),
        "error": len(report["error"]),
    }

    if not args.dry_run and report["ok"]:
        catalog["updated_at"] = now_iso()
        catalog_path.write_text(
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"  geschrieben: {catalog_path}")

    reports_dir = root / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    rep_path = reports_dir / f"vision_{report['run_id']}.json"
    if not args.dry_run:
        rep_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"  report: {rep_path}")

    print(
        f"Fertig: {report['counts']['ok']} ok, "
        f"{report['counts']['skip']} skip, {report['counts']['error']} error"
    )
    if args.require and report["error"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
