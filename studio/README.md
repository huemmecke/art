# Werkarchiv Studio — echte Localhost-App

Next.js 15 App auf **http://127.0.0.1:8787**

- Katalog (Motive, Medien, EXIF/Meta editieren → `catalog.json`)
- Projektboard (Phasen, Milestones, Tests, Todos, Learnings)
- Design-Tokens: `tokens.css`

## Mac — einmalig nachziehen (iCloud-werkarchiv ohne `studio/`)

Dein iCloud-Pfad hat oft nur `catalog/` (kein `.git`, kein `studio/`). Dann **nicht** `git pull` / `cd studio` — erst Studio holen:

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"

# Studio + Fonts vom PR-Branch (braucht git + Netzwerk)
tmp=$(mktemp -d)
git clone --branch cursor/catalog-pipeline-board-de5c --single-branch --depth 1 \
  https://github.com/huemmecke/art.git "$tmp/art"
rsync -a --delete --exclude node_modules --exclude .next "$tmp/art/studio/" "$PWD/studio/"
rsync -a "$tmp/art/fonts/" "$PWD/fonts/"
rm -rf "$tmp"
```

Oder, sobald `catalog/scripts/sync_studio_mac.sh` lokal liegt:

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
curl -fsSL "https://raw.githubusercontent.com/huemmecke/art/cursor/catalog-pipeline-board-de5c/catalog/scripts/sync_studio_mac.sh" \
  -o catalog/scripts/sync_studio_mac.sh
chmod +x catalog/scripts/sync_studio_mac.sh
bash catalog/scripts/sync_studio_mac.sh
```

## Mac — starten

Im Ordner **`studio/`** (nicht im werkarchiv-Root):

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv/studio"
export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv
npm install
npm run studio
```

Oder Doppelklick: `Katalog-studio.command` (öffnet den Browser).

Produktion lokal:

```bash
npm run build && npm start
```

Browser: [http://127.0.0.1:8787/katalog](http://127.0.0.1:8787/katalog)

## Voraussetzung

- Node.js 20+ (LTS)
- `catalog.json` unter `$CATALOG_DATA_ROOT` (sonst leere Motiv-Liste, App läuft trotzdem)
- Fonts aus `../fonts` (Website-Ordner im Repo; Sync-Skript legt sie an)

## Stack

App Router · React 19 · TypeScript · Route Handlers für Dateisystem-Zugriff auf CatalogData.
