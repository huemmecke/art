# Mac Quickstart — Neustart ohne Rätselraten

Projektroot (iCloud, oft **kein** `.git`):

```text
/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv
```

**zsh:** Nur nackte Befehle pasten — keine `#`-Kommentare und keine `1)` / `2)`-Nummerierung (sonst `cd: too many arguments` oder `parse error near ')'`).

## WebP-Vorschaubilder (wichtig — sonst hängt Studio)

Ohne Previews lädt das Grid Vollbilder/Videos und friert ein.

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
source catalog/.venv/bin/activate
export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv
python catalog/scripts/build_web_previews.py --thumbs --posters
```

Ausgabe: `~/CatalogData/werkarchiv/derivatives/preview/{work_id}.webp`

## Studio mit CatalogData

```bash
lsof -nP -iTCP:8787 -sTCP:LISTEN -t | xargs kill -9 2>/dev/null
sleep 1
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv
npm run studio
```

Browser: http://127.0.0.1:8787/katalog  
Daten: `catalog.json` + Medien unter `~/CatalogData/werkarchiv/work/ready/`

Gruppieren: rechts Bildgruppen, links Videos aus `Desktop/art/video_mp4`. Zuweisungen liegen in `~/CatalogData/werkarchiv/studio/video-assignments.json` und `catalog.json`.

Wenn nur Demo-Motiv erscheint: `CATALOG_DATA_ROOT` fehlt, alter Server auf :8787, oder Cursor-Cloud-Preview (kein Mac-Filesystem).

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
bash catalog/scripts/studio_doctor_mac.sh
export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv
lsof -nP -iTCP:8787 -sTCP:LISTEN -t | xargs kill -9 2>/dev/null || true
npm run studio
```

Danach Browser: `http://127.0.0.1:8787/katalog` — Check:

```bash
curl -s http://127.0.0.1:8787/api/info | python3 -m json.tool
```

Erwartet: `"demo": false`, `"work_count"` ≫ 1, `data_root` endet auf `CatalogData/werkarchiv`.

Demo absichtlich: `STUDIO_DEMO=1 npm run studio`.

## Studio-Code aktualisieren

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
bash catalog/scripts/sync_studio_mac.sh
```

## Foto-Skripte nachziehen

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
curl -fsSL "https://raw.githubusercontent.com/huemmecke/art/cursor/catalog-pipeline-board-de5c/catalog/scripts/sync_photos_tools_mac.sh" -o catalog/scripts/sync_photos_tools_mac.sh
bash catalog/scripts/sync_photos_tools_mac.sh
```

## Fotos-Album exportieren

```bash
bash catalog/scripts/export_art_hooks_photos.sh
```

```bash
bash catalog/scripts/export_art_studio_photos.sh
```

## HEIC/JPG → JPG (max Qualität, gleiche Pixelgröße)

```bash
bash catalog/scripts/heic_jpg_to_jpg.sh /Users/martinhuemmecke/Desktop/art/art_hooks
```

Details: [apple-photos-export.md](apple-photos-export.md)

## Pipeline — sauberer Neustart (nach JPG/MP4-Export)

```bash
mkdir -p ~/CatalogData/werkarchiv/inbox
```

```bash
find ~/CatalogData/werkarchiv/inbox -mindepth 1 -delete
```

```bash
cp -n /Users/martinhuemmecke/Desktop/art/bilder_jpg/* ~/CatalogData/werkarchiv/inbox/
```

```bash
cp -n /Users/martinhuemmecke/Desktop/art/video_mp4/* ~/CatalogData/werkarchiv/inbox/
```

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
```

```bash
bash catalog/scripts/reset_and_rerun.sh
```

## Pipeline-Ingest (inkrementell, ohne Reset)

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
source catalog/config/local-paths.env
source catalog/.venv/bin/activate
python catalog/scripts/ingest.py
```

Oder Doppelklick `Katalog-starten.command` / `Katalog-reset-starten.command`.
