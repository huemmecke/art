#!/usr/bin/env python3
"""Werkarchiv Studio — Katalog-Backend + Projektboard neben der Website.

  python studio/app.py
  → http://127.0.0.1:8787

Liest/schreibt $CATALOG_DATA_ROOT/catalog.json (Default aus pipeline.yaml).
Projektplan: studio/project/plan.yaml
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

STUDIO_ROOT = Path(__file__).resolve().parent
REPO_ROOT = STUDIO_ROOT.parent
CATALOG_SCRIPTS = REPO_ROOT / "catalog" / "scripts"
PLAN_PATH = STUDIO_ROOT / "project" / "plan.yaml"
REPORTS_DIR = REPO_ROOT / "catalog" / "docs" / "reports"
TICKETS_DIR = REPO_ROOT / "catalog" / "board" / "tickets"
FONTS_DIR = REPO_ROOT / "fonts"

if str(CATALOG_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(CATALOG_SCRIPTS))

from paths import data_root, load_pipeline_config  # noqa: E402

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None


def load_plan() -> dict:
    if yaml is None:
        return {"error": "PyYAML fehlt", "phases": [], "todos": [], "constants": {}}
    if not PLAN_PATH.is_file():
        return {"phases": [], "todos": [], "constants": {}}
    with PLAN_PATH.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def list_reports() -> list[dict]:
    if not REPORTS_DIR.is_dir():
        return []
    out = []
    for p in sorted(REPORTS_DIR.glob("*.md"), reverse=True):
        out.append(
            {
                "name": p.name,
                "path": str(p.relative_to(REPO_ROOT)),
            }
        )
    return out


def list_tickets() -> list[dict]:
    if not TICKETS_DIR.is_dir():
        return []
    out = []
    for p in sorted(TICKETS_DIR.glob("T*.md")):
        text = p.read_text(encoding="utf-8", errors="replace")
        title = p.stem
        status = ""
        m = re.search(r"^title:\s*(.+)$", text, re.M | re.I)
        if m:
            title = m.group(1).strip().strip("\"'")
        else:
            hm = re.search(r"^#\s+(.+)$", text, re.M)
            if hm:
                title = hm.group(1).strip()
        sm = re.search(r"^status:\s*(.+)$", text, re.M | re.I)
        if sm:
            status = sm.group(1).strip().strip("\"'")
        out.append(
            {
                "id": p.stem,
                "title": title,
                "status": status,
                "path": str(p.relative_to(REPO_ROOT)),
            }
        )
    return out


class StudioApp:
    def __init__(self, root: Path, catalog_path: Path):
        self.root = root.resolve()
        self.catalog_path = catalog_path.resolve()

    def load(self) -> dict:
        if not self.catalog_path.is_file():
            return {
                "schema": "huemmecke.catalog/v0",
                "work_count": 0,
                "asset_count": 0,
                "works": [],
            }
        return json.loads(self.catalog_path.read_text(encoding="utf-8"))

    def save(self, catalog: dict) -> None:
        self.catalog_path.parent.mkdir(parents=True, exist_ok=True)
        self.catalog_path.write_text(
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def update_work(self, payload: dict) -> dict:
        catalog = self.load()
        wid = payload.get("work_id")
        work = next((w for w in catalog.get("works") or [] if w.get("work_id") == wid), None)
        if not work:
            raise KeyError(wid)

        cat = work.setdefault("catalog", {})
        if "title" in payload:
            cat["title"] = payload["title"]
        if "description" in payload:
            cat["description"] = payload["description"]
        if "keywords" in payload:
            cat["keywords"] = payload["keywords"]
        if payload.get("work_group"):
            cat["work_group"] = payload["work_group"]
        if "also_on" in payload:
            work["also_on"] = payload["also_on"]
        if "notes" in payload:
            enr = work.setdefault("enrichment", {})
            enr["notes"] = payload["notes"]

        if "year" in payload and payload["year"] not in (None, ""):
            cy = work.setdefault("creation_year", {})
            try:
                cy["value"] = int(str(payload["year"]).strip())
            except ValueError:
                cy["value"] = payload["year"]
            cy["source"] = "manual"
            cy["needs_review"] = False

        if "technique" in payload and payload["technique"] not in (None, ""):
            tech = work.setdefault("technique", {})
            tech["value"] = payload["technique"]
            tech["source"] = "manual"
            tech["needs_review"] = False
            cat["technique"] = payload["technique"]

        cap_in = payload.get("capture") or {}
        if cap_in:
            cap = work.setdefault("capture", {})
            if cap_in.get("datetime"):
                cap["datetime"] = cap_in["datetime"]
                cap["source"] = "manual"
            if cap_in.get("location"):
                loc = dict(cap.get("location") or {})
                loc.update(cap_in["location"])
                loc["source"] = "manual"
                cap["location"] = loc
            if cap_in.get("device_text"):
                parts = str(cap_in["device_text"]).split(None, 1)
                device = dict(cap.get("device") or {})
                if len(parts) == 1:
                    device["model"] = parts[0]
                else:
                    device["make"] = parts[0]
                    device["model"] = parts[1]
                cap["device"] = device

        frontal = payload.get("set_frontal") or payload.get("frontal_asset_id")
        if frontal:
            aid = frontal
            pres = work.setdefault(
                "presentation",
                {
                    "frontal_asset_id": None,
                    "status": "ok",
                    "confidence": 1.0,
                    "source": "manual",
                    "needs_review": False,
                    "notes": "",
                },
            )
            for role in ("stills", "framed", "videos"):
                for m in (work.get("members") or {}).get(role) or []:
                    if m.get("role") == "frontal" and m.get("asset_id") != aid:
                        if not str(m.get("asset_id", "")).endswith("__frontal"):
                            m["role"] = "still" if role == "stills" else m.get("role")
                    if m.get("asset_id") == aid:
                        m["role"] = "frontal"
            pres.update(
                {
                    "frontal_asset_id": aid,
                    "status": "ok",
                    "confidence": 1.0,
                    "source": "manual",
                    "needs_review": False,
                    "notes": "manuell in Studio",
                }
            )

        catalog["work_count"] = len(catalog.get("works") or [])
        self.save(catalog)
        return work


def safe_repo_file(rel: str) -> Path | None:
    if not rel or ".." in Path(rel).parts:
        return None
    path = (REPO_ROOT / rel).resolve()
    if not str(path).startswith(str(REPO_ROOT.resolve())):
        return None
    if not path.is_file():
        return None
    return path


def make_handler(app: StudioApp):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:
            print("%s - %s" % (self.address_string(), fmt % args))

        def _send(self, code: int, body: bytes, content_type: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self._send(code, raw, "application/json; charset=utf-8")

        def _file(self, path: Path, content_type: str | None = None) -> None:
            ctype = content_type or mimetypes.guess_type(str(path))[0] or "application/octet-stream"
            if path.suffix == ".css":
                ctype = "text/css; charset=utf-8"
            elif path.suffix == ".js":
                ctype = "application/javascript; charset=utf-8"
            elif path.suffix == ".html":
                ctype = "text/html; charset=utf-8"
            elif path.suffix == ".md":
                ctype = "text/markdown; charset=utf-8"
            self._send(200, path.read_bytes(), ctype)

        def do_GET(self) -> None:
            u = urlparse(self.path)
            path = u.path

            if path in ("/", "/index.html"):
                self._file(STUDIO_ROOT / "index.html", "text/html; charset=utf-8")
                return

            if path == "/tokens.css":
                self._file(STUDIO_ROOT / "tokens.css")
                return

            if path.startswith("/static/"):
                rel = path[len("/static/") :]
                if ".." in rel.split("/"):
                    self._json(400, {"error": "bad path"})
                    return
                fp = STUDIO_ROOT / "static" / rel
                # Allow tokens import via ../tokens.css from CSS — also map
                if not fp.is_file() and rel == "tokens.css":
                    fp = STUDIO_ROOT / "tokens.css"
                if not fp.is_file():
                    self._json(404, {"error": "not found"})
                    return
                self._file(fp)
                return

            if path.startswith("/fonts/"):
                name = path[len("/fonts/") :]
                if ".." in name.split("/"):
                    self._json(400, {"error": "bad path"})
                    return
                fp = FONTS_DIR / name
                if not fp.is_file():
                    self._json(404, {"error": "not found"})
                    return
                self._file(fp)
                return

            if path == "/api/info":
                self._json(
                    200,
                    {
                        "data_root": str(app.root),
                        "catalog_path": str(app.catalog_path),
                        "catalog_exists": app.catalog_path.is_file(),
                        "plan_path": str(PLAN_PATH),
                        "studio_root": str(STUDIO_ROOT),
                    },
                )
                return

            if path == "/api/catalog":
                cat = app.load()
                self._json(
                    200,
                    {
                        "path": str(app.catalog_path),
                        "work_count": cat.get("work_count") or len(cat.get("works") or []),
                        "works": cat.get("works") or [],
                    },
                )
                return

            if path == "/api/plan":
                self._json(200, load_plan())
                return

            if path == "/api/reports":
                self._json(200, list_reports())
                return

            if path == "/api/tickets":
                self._json(200, list_tickets())
                return

            if path == "/api/file":
                qs = parse_qs(u.query)
                rel = unquote((qs.get("path") or [""])[0])
                fp = safe_repo_file(rel)
                if not fp:
                    self._json(404, {"error": "not found"})
                    return
                self._file(fp)
                return

            if path == "/media":
                qs = parse_qs(u.query)
                rel = unquote((qs.get("path") or [""])[0])
                if not rel or ".." in Path(rel).parts:
                    self._json(400, {"error": "bad path"})
                    return
                media = Path(rel)
                if not media.is_absolute():
                    media = app.root / media
                media = media.resolve()
                if not str(media).startswith(str(app.root)) or not media.is_file():
                    self._json(404, {"error": "not found"})
                    return
                ctype = mimetypes.guess_type(str(media))[0] or "application/octet-stream"
                self._send(200, media.read_bytes(), ctype)
                return

            self._json(404, {"error": "not found"})

        def do_POST(self) -> None:
            u = urlparse(self.path)
            if u.path != "/api/work":
                self._json(404, {"error": "not found"})
                return
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n)
            try:
                payload = json.loads(raw.decode("utf-8"))
                work = app.update_work(payload)
                self._json(200, {"ok": True, "work": work})
            except KeyError as e:
                self._json(404, {"error": f"unknown work {e}"})
            except Exception as e:  # noqa: BLE001
                self._json(400, {"error": str(e)})

    return Handler


def main() -> None:
    p = argparse.ArgumentParser(description="Werkarchiv Studio (Katalog + Projektboard)")
    p.add_argument("--config", type=Path, default=None)
    p.add_argument("--catalog", type=Path, default=None)
    p.add_argument("--data-root", type=Path, default=None)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8787)
    args = p.parse_args()

    cfg = load_pipeline_config(args.config)
    root = Path(args.data_root).expanduser().resolve() if args.data_root else data_root(cfg)
    # Prefer werkarchiv subfolder if present
    if (root / "werkarchiv" / "catalog.json").is_file() and not (root / "catalog.json").is_file():
        root = root / "werkarchiv"
    catalog_path = args.catalog or (root / "catalog.json")

    app = StudioApp(root, catalog_path)
    handler = make_handler(app)
    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"Studio:   http://{args.host}:{args.port}")
    print(f"  catalog: {catalog_path}{' (fehlt noch)' if not catalog_path.is_file() else ''}")
    print(f"  data:    {root}")
    print(f"  plan:    {PLAN_PATH}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    main()
