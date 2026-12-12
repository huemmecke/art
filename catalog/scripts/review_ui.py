#!/usr/bin/env python3
"""Lokale Review-UI: Werke sichten, also_on/Frontal/Meta korrigieren.

  python catalog/scripts/review_ui.py
  → http://127.0.0.1:8765
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from paths import data_root, load_pipeline_config

HTML = r"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Werkarchiv Review</title>
<style>
  :root { --bg:#f4f1ec; --ink:#1c1917; --muted:#78716c; --line:#d6d3d1; --card:#fff; --acc:#0f766e; }
  * { box-sizing: border-box; }
  body { margin:0; font-family: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif;
         background: radial-gradient(1200px 600px at 10% -10%, #e7e5e4, transparent), var(--bg); color:var(--ink); }
  header { padding:1.25rem 1.5rem; border-bottom:1px solid var(--line); display:flex; gap:1rem; align-items:baseline; flex-wrap:wrap; }
  header h1 { font-size:1.35rem; margin:0; letter-spacing:.02em; }
  header .meta { color:var(--muted); font-size:.9rem; }
  main { display:grid; grid-template-columns: 320px 1fr; min-height: calc(100vh - 64px); }
  #list { border-right:1px solid var(--line); overflow:auto; max-height: calc(100vh - 64px); background:rgba(255,255,255,.55); }
  #list input { width:100%; padding:.65rem .8rem; border:0; border-bottom:1px solid var(--line); background:transparent; font:inherit; }
  .item { padding:.7rem .9rem; border-bottom:1px solid var(--line); cursor:pointer; }
  .item:hover, .item.active { background:#fff; }
  .item .id { font-family: ui-monospace, Menlo, monospace; font-size:.78rem; color:var(--muted); }
  .item .title { font-size:.95rem; }
  .badges { display:flex; gap:.35rem; flex-wrap:wrap; margin-top:.25rem; }
  .badge { font-size:.68rem; text-transform:uppercase; letter-spacing:.04em; border:1px solid var(--line); padding:.1rem .35rem; border-radius:2px; color:var(--muted); }
  .badge.warn { border-color:#b45309; color:#b45309; }
  .badge.ok { border-color:var(--acc); color:var(--acc); }
  #detail { padding:1.25rem 1.5rem 2rem; overflow:auto; max-height: calc(100vh - 64px); }
  .grid { display:grid; grid-template-columns: 1fr 1fr; gap:1rem; }
  @media (max-width: 960px) { main, .grid { grid-template-columns: 1fr; } #list { max-height: 40vh; } }
  .panel { background:var(--card); border:1px solid var(--line); padding:1rem; }
  .panel h2 { margin:0 0 .75rem; font-size:1rem; }
  label { display:block; font-size:.8rem; color:var(--muted); margin:.55rem 0 .2rem; }
  input[type=text], textarea { width:100%; padding:.5rem .6rem; border:1px solid var(--line); background:#fafaf9; font:inherit; }
  textarea { min-height: 5rem; resize:vertical; }
  .thumbs { display:flex; flex-wrap:wrap; gap:.5rem; }
  .thumbs figure { margin:0; width:140px; }
  .thumbs img { width:140px; height:140px; object-fit:cover; border:1px solid var(--line); background:#e7e5e4; display:block; }
  .thumbs figcaption { font-size:.7rem; color:var(--muted); margin-top:.2rem; word-break:break-all; }
  .thumbs figure.frontal img { outline:2px solid var(--acc); }
  button, .btn { appearance:none; border:1px solid var(--ink); background:var(--ink); color:#fff; padding:.55rem .9rem; font:inherit; cursor:pointer; }
  button.secondary { background:transparent; color:var(--ink); }
  .row { display:flex; gap:.5rem; flex-wrap:wrap; margin-top:1rem; align-items:center; }
  .capture { font-family: ui-monospace, Menlo, monospace; font-size:.78rem; white-space:pre-wrap; color:var(--muted); }
  .status { margin-left:auto; color:var(--muted); font-size:.85rem; }
</style>
</head>
<body>
<header>
  <h1>Werkarchiv Review</h1>
  <div class="meta" id="hdr">Lade…</div>
  <div class="status" id="saveStatus"></div>
</header>
<main>
  <aside id="list">
    <input id="q" placeholder="Filter ID / Titel / Keyword…" />
    <div id="items"></div>
  </aside>
  <section id="detail"><p class="meta">Werk wählen.</p></section>
</main>
<script>
const state = { works: [], selected: null };

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

function badge(work) {
  const bits = [];
  const p = work.presentation || {};
  if (p.status === 'ok') bits.push('<span class="badge ok">frontal ok</span>');
  else if (p.status === 'needs_review') bits.push('<span class="badge warn">frontal review</span>');
  else if (p.status === 'unavailable') bits.push('<span class="badge">kein frontal</span>');
  if ((work.also_on || []).length) bits.push('<span class="badge ok">also_on</span>');
  if ((work.enrichment || {}).multi_work) bits.push('<span class="badge warn">sheet</span>');
  return bits.join('');
}

function renderList() {
  const q = (document.getElementById('q').value || '').toLowerCase();
  const box = document.getElementById('items');
  box.innerHTML = '';
  state.works.forEach((w, i) => {
    const title = (w.catalog && w.catalog.title) || '';
    const kw = ((w.catalog && w.catalog.keywords) || []).join(' ');
    const hay = `${w.work_id} ${title} ${kw}`.toLowerCase();
    if (q && !hay.includes(q)) return;
    const el = document.createElement('div');
    el.className = 'item' + (state.selected === i ? ' active' : '');
    el.innerHTML = `<div class="id">${w.work_id}</div><div class="title">${title || '—'}</div><div class="badges">${badge(w)}</div>`;
    el.onclick = () => { state.selected = i; renderList(); renderDetail(); };
    box.appendChild(el);
  });
}

function mediaUrl(path) {
  return '/media?path=' + encodeURIComponent(path);
}

function allMedia(w) {
  const m = w.members || {};
  return [...(m.stills||[]), ...(m.framed||[]), ...(m.videos||[])];
}

function renderDetail() {
  const d = document.getElementById('detail');
  const w = state.works[state.selected];
  if (!w) { d.innerHTML = '<p class="meta">Werk wählen.</p>'; return; }
  const cat = w.catalog || {};
  const pres = w.presentation || {};
  const cap = w.capture || {};
  const cy = w.creation_year || {};
  const frontal = pres.frontal_asset_id;
  const thumbs = allMedia(w).map(m => {
    const isF = m.asset_id === frontal || m.role === 'frontal';
    const isVid = (m.role === 'video') || /\.(mov|mp4|m4v)$/i.test(m.path||'');
    const img = isVid
      ? `<div style="width:140px;height:140px;display:flex;align-items:center;justify-content:center;border:1px solid var(--line);background:#e7e5e4;font-size:.75rem;color:var(--muted)">VIDEO</div>`
      : `<img src="${mediaUrl(m.path)}" alt="${m.asset_id}" loading="lazy"/>`;
    return `<figure class="${isF?'frontal':''}" data-aid="${m.asset_id}">${img}<figcaption>${m.asset_id}<br/>${m.role||''}</figcaption></figure>`;
  }).join('');

  d.innerHTML = `
  <div class="grid">
    <div class="panel">
      <h2>${w.work_id}</h2>
      <label>Titel</label>
      <input type="text" id="f_title" value="${(cat.title||'').replaceAll('"','&quot;')}"/>
      <label>Beschreibung</label>
      <textarea id="f_desc">${cat.description||''}</textarea>
      <label>Keywords (Komma)</label>
      <input type="text" id="f_kw" value="${((cat.keywords)||[]).join(', ')}"/>
      <label>also_on (Gruppenfoto-IDs, Komma)</label>
      <input type="text" id="f_also" value="${((w.also_on)||[]).join(', ')}"/>
      <label>work_group</label>
      <input type="text" id="f_wg" value="${cat.work_group||''}"/>
      <div class="row">
        <button id="btnSave">Speichern</button>
        <button class="secondary" id="btnFrontal">Angeklicktes Bild = Frontal</button>
      </div>
    </div>
    <div class="panel">
      <h2>Medien</h2>
      <div class="thumbs" id="thumbs">${thumbs || '<p class="meta">keine Medien</p>'}</div>
      <h2 style="margin-top:1rem">Capture / Jahr</h2>
      <div class="capture">${JSON.stringify({creation_year: cy, capture: cap, presentation: pres}, null, 2)}</div>
    </div>
  </div>`;

  let picked = frontal;
  d.querySelectorAll('#thumbs figure').forEach(fig => {
    fig.onclick = () => {
      picked = fig.dataset.aid;
      d.querySelectorAll('#thumbs figure').forEach(f => f.classList.toggle('frontal', f.dataset.aid === picked));
    };
  });
  document.getElementById('btnFrontal').onclick = async () => {
    if (!picked) { alert('Bild anklicken'); return; }
    await saveWork({ set_frontal: picked });
  };
  document.getElementById('btnSave').onclick = async () => {
    await saveWork({});
  };
}

async function saveWork(extra) {
  const w = state.works[state.selected];
  const body = {
    work_id: w.work_id,
    title: document.getElementById('f_title').value,
    description: document.getElementById('f_desc').value,
    keywords: document.getElementById('f_kw').value.split(',').map(s => s.trim()).filter(Boolean),
    also_on: document.getElementById('f_also').value.split(',').map(s => s.trim()).filter(Boolean),
    work_group: document.getElementById('f_wg').value.trim(),
    ...extra,
  };
  document.getElementById('saveStatus').textContent = 'Speichere…';
  const res = await api('/api/work', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body) });
  state.works[state.selected] = res.work;
  document.getElementById('saveStatus').textContent = 'Gespeichert ' + new Date().toLocaleTimeString();
  renderList();
  renderDetail();
}

async function boot() {
  const data = await api('/api/catalog');
  state.works = data.works || [];
  document.getElementById('hdr').textContent = `${data.work_count} Werke · ${data.path}`;
  document.getElementById('q').oninput = renderList;
  renderList();
}
boot().catch(err => { document.getElementById('hdr').textContent = String(err); });
</script>
</body>
</html>
"""


class ReviewApp:
    def __init__(self, root: Path, catalog_path: Path):
        self.root = root.resolve()
        self.catalog_path = catalog_path.resolve()

    def load(self) -> dict:
        return json.loads(self.catalog_path.read_text(encoding="utf-8"))

    def save(self, catalog: dict) -> None:
        self.catalog_path.write_text(
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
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
        if "work_group" in payload and payload["work_group"]:
            cat["work_group"] = payload["work_group"]
        if "also_on" in payload:
            work["also_on"] = payload["also_on"]
            # Sheet-Flag am Ziel optional belassen — Anzeige über also_on
        if payload.get("set_frontal"):
            aid = payload["set_frontal"]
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
            # role am Member setzen
            for role in ("stills", "framed", "videos"):
                for m in (work.get("members") or {}).get(role) or []:
                    if m.get("role") == "frontal" and m.get("asset_id") != aid:
                        if str(m.get("asset_id", "")).endswith("__frontal"):
                            pass  # derived frontal file keeps role
                        else:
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
                    "notes": "manuell in Review-UI",
                }
            )
        self.save(catalog)
        return work


def make_handler(app: ReviewApp):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:
            print("%s - %s" % (self.address_string(), fmt % args))

        def _send(self, code: int, body: bytes, content_type: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj: dict) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self._send(code, raw, "application/json; charset=utf-8")

        def do_GET(self) -> None:
            u = urlparse(self.path)
            if u.path in ("/", "/index.html"):
                self._send(200, HTML.encode("utf-8"), "text/html; charset=utf-8")
                return
            if u.path == "/api/catalog":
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
            if u.path == "/media":
                qs = parse_qs(u.query)
                rel = unquote((qs.get("path") or [""])[0])
                if not rel or ".." in rel.split("/"):
                    self._json(400, {"error": "bad path"})
                    return
                path = Path(rel)
                if not path.is_absolute():
                    path = app.root / path
                path = path.resolve()
                if not str(path).startswith(str(app.root)) or not path.is_file():
                    self._json(404, {"error": "not found"})
                    return
                ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
                data = path.read_bytes()
                self._send(200, data, ctype)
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
    p = argparse.ArgumentParser(description="Lokale Review-UI für catalog.json")
    p.add_argument("--config", type=Path, default=None)
    p.add_argument("--catalog", type=Path, default=None)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    args = p.parse_args()

    cfg = load_pipeline_config(args.config)
    root = data_root(cfg)
    catalog_path = args.catalog or (root / "catalog.json")
    if not catalog_path.is_file():
        raise SystemExit(f"catalog.json fehlt: {catalog_path}")

    app = ReviewApp(root, catalog_path)
    handler = make_handler(app)
    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"Review-UI: http://{args.host}:{args.port}")
    print(f"  catalog: {catalog_path}")
    print(f"  data:    {root}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    main()
