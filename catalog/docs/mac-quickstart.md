# Mac Quickstart — Neustart ohne Rätselraten

Projektroot (iCloud, oft **kein** `.git`):

```text
/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv
```

**zsh:** Keine Paste-Kommentare mit `1)` / `2)` — sonst `parse error near ')'`. Nur nackte Befehle.

## Studio mit CatalogData

```bash
lsof -nP -iTCP:8787 -sTCP:LISTEN -t | xargs kill -9 2>/dev/null
sleep 1
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv/studio"
export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv
npm run studio
```

Browser: http://127.0.0.1:8787/katalog  
Daten: `catalog.json` + Medien unter `~/CatalogData/werkarchiv/work/ready/`

Wenn nur Demo-Motiv erscheint: `CATALOG_DATA_ROOT` fehlt oder Cloud-Web-App (kein Mac-Filesystem).

## Studio-Code aktualisieren

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
bash catalog/scripts/sync_studio_mac.sh
```

## Fotos-Album exportieren

```bash
bash catalog/scripts/export_art_hooks_photos.sh
```

```bash
bash catalog/scripts/export_art_studio_photos.sh
```

Details: [apple-photos-export.md](apple-photos-export.md)

## Pipeline-Ingest

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
source catalog/config/local-paths.env
source catalog/.venv/bin/activate
python catalog/scripts/ingest.py
```

Oder Doppelklick `Katalog-starten.command`.
