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

**Gruppieren:** http://127.0.0.1:8787/gruppieren — Pipeline-Vorschläge prüfen, Member raus/dazu, Jahr setzen, Gruppe übernehmen.

## Projektroot-Launcher

Wenn Root-`package.json` vorhanden: `npm run studio` oder Doppelklick `Katalog-studio.command`.  
Nachziehen: `bash catalog/scripts/sync_studio_mac.sh`

## Stack

App Router · React 19 · TypeScript · Tokens `tokens.css` · `/api/file` nur Reports/Tickets-Markdown.
