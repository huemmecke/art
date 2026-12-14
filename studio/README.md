# Werkarchiv Studio — Localhost-App

Next.js 15 auf **http://127.0.0.1:8787** — Katalog, Meta-Edit, Projektboard.

**Neustart / Mac-Gesamtüberblick:** [../README.md](../README.md) · [../catalog/docs/mac-quickstart.md](../catalog/docs/mac-quickstart.md)

## Start mit echten Daten (bewährt)

```bash
lsof -nP -iTCP:8787 -sTCP:LISTEN -t | xargs kill -9 2>/dev/null
sleep 1
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv/studio"
export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv
npm run studio
```

Medien: `~/CatalogData/werkarchiv/work/ready/` · Meta: `catalog.json`  
Ohne CatalogData → Demo-Fixture.

Starter beendet Altprozesse auf `:8787` selbst; `outputFileTracingRoot` = `studio/`.

**Cold-Start unter iCloud:** `Ready` kann ~15–25 min dauern; erste `/katalog`-Compile ~5 min, danach ~2 s. Nicht killen — warten. Messung: [catalog/docs/reports/2026-12-14-pipeline-run-timings.md](../catalog/docs/reports/2026-12-14-pipeline-run-timings.md).

## Projektroot-Launcher

Wenn Root-`package.json` vorhanden: `npm run studio` oder Doppelklick `Katalog-studio.command`.  
Nachziehen: `bash catalog/scripts/sync_studio_mac.sh`

## Stack

App Router · React 19 · TypeScript · Tokens `tokens.css` · `/api/file` nur Reports/Tickets-Markdown.
