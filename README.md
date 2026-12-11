# Werkarchiv (lokal)

Mac-Projektroot (iCloud):  
`/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv`

Code oft **ohne** `.git` (nur `catalog/` + `studio/` via Sync). Medien **außerhalb** iCloud.

## Pfade

| Was | Wo |
|---|---|
| Code | dieser Ordner (`catalog/`, `studio/`, `fonts/`) |
| Katalog + Meta | `~/CatalogData/werkarchiv/catalog.json` |
| Fertige Medien | `~/CatalogData/werkarchiv/work/ready/` |
| Inbox | `~/CatalogData/werkarchiv/inbox/` |
| Modelle | `~/CatalogModels/` |
| Studio UI | http://127.0.0.1:8787/katalog |
| Review UI | http://127.0.0.1:8765 |
| GitHub-Branch | `cursor/catalog-pipeline-board-de5c` · PR [#8](https://github.com/huemmecke/art/pull/8) |

## Studio neu starten (echte Daten)

Keine Kommentarzeilen mit `1)` in zsh pasten.

```bash
lsof -nP -iTCP:8787 -sTCP:LISTEN -t | xargs kill -9 2>/dev/null
sleep 1

cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv/studio"
export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv
npm run studio
```

Oder Projektroot (wenn `package.json` mit Script `studio` liegt):

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv
npm run studio
```

Doppelklick: `Katalog-studio.command`

## Code vom PR-Branch nachziehen

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
bash catalog/scripts/sync_studio_mac.sh
```

Falls Sync-Script fehlt: siehe [studio/README.md](studio/README.md) (Clone+rsync).

## Apple Fotos → Export

Dokumentation + Befehle: [catalog/docs/apple-photos-export.md](catalog/docs/apple-photos-export.md)

```bash
bash catalog/scripts/sync_photos_tools_mac.sh
bash catalog/scripts/export_art_hooks_photos.sh
bash catalog/scripts/export_art_studio_photos.sh
bash catalog/scripts/heic_jpg_to_jpg.sh /Users/martinhuemmecke/Desktop/art/art_hooks
```

Doppelklick: `catalog/Katalog-fotos-export-hooks.command` · `catalog/Katalog-fotos-export.command` · `catalog/Katalog-heic-jpg-to-jpg.command`

## Pipeline

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
source catalog/config/local-paths.env
source catalog/.venv/bin/activate
python catalog/scripts/board.py next
```

Doppelklick: `catalog/Katalog-starten.command` · Überblick: [catalog/docs/overview.md](catalog/docs/overview.md)

## Für Agents / Claude (Weiterarbeit)

Stand und nächste Schritte: [catalog/docs/reports/2026-12-09-studio-localhost.md](catalog/docs/reports/2026-12-09-studio-localhost.md)  
Regeln: [AGENTS.md](AGENTS.md) · Plan: [studio/project/plan.yaml](studio/project/plan.yaml)
