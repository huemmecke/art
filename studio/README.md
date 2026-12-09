# Werkarchiv Studio — echte Localhost-App

Next.js 15 App auf **http://127.0.0.1:8787**

- Katalog (Motive, Medien, EXIF/Meta editieren → `catalog.json`)
- Projektboard (Phasen, Milestones, Tests, Todos, Learnings)
- Design-Tokens: `tokens.css`

## Sofort starten (Projektroot)

Im iCloud-`werkarchiv`-Ordner (auch ohne `.git`):

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
npm run studio
```

Das Script holt `studio/` bei Bedarf, installiert Dependencies und startet die App.  
Mit echten Daten: legt `CATALOG_DATA_ROOT=~/CatalogData/werkarchiv` an (Default). Ohne `catalog.json` → Demo-Fixture.

Oder Doppelklick: **`Katalog-studio.command`** im Projektroot.

## Mac — einmalig nachziehen (falls Root-Launcher fehlt)

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"

tmp=$(mktemp -d)
git clone --branch cursor/catalog-pipeline-board-de5c --single-branch --depth 1 \
  https://github.com/huemmecke/art.git "$tmp/art"
rsync -a --delete --exclude node_modules --exclude .next "$tmp/art/studio/" "$PWD/studio/"
rsync -a "$tmp/art/fonts/" "$PWD/fonts/"
mkdir -p scripts
cp -f "$tmp/art/package.json" "$PWD/package.json"
cp -f "$tmp/art/scripts/start-studio.mjs" scripts/
cp -f "$tmp/art/Katalog-studio.command" .
cp -f "$tmp/art/catalog/scripts/sync_studio_mac.sh" catalog/scripts/
chmod +x scripts/start-studio.mjs Katalog-studio.command catalog/scripts/sync_studio_mac.sh
rm -rf "$tmp"

npm run studio
```

Später: `bash catalog/scripts/sync_studio_mac.sh` dann wieder `npm run studio`.

## Direkt in `studio/` (wenn Root noch kein `npm run studio` hat)

```bash
# alten Server auf :8787 stoppen, dann mit echten Daten starten
lsof -nP -iTCP:8787 -sTCP:LISTEN -t | xargs kill 2>/dev/null

cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv/studio"
export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv
npm install
npm run studio
```

Der Starter beendet bei erneutem Start selbst einen alten Prozess auf Port 8787.

Produktion lokal: `npm run build && npm start`  
Browser: [http://127.0.0.1:8787/katalog](http://127.0.0.1:8787/katalog)

## Voraussetzung

- Node.js 20+ (LTS)
- Optional: `catalog.json` unter `$CATALOG_DATA_ROOT` (sonst Demo-Fixture)
- Fonts aus `../fonts`

## Stack

App Router · React 19 · TypeScript · Route Handlers für Dateisystem-Zugriff auf CatalogData.
