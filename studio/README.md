# Werkarchiv Studio — echte Localhost-App

Next.js 15 App auf **http://127.0.0.1:8787**

- Katalog (Motive, Medien, EXIF/Meta editieren → `catalog.json`)
- Projektboard (Phasen, Milestones, Tests, Todos, Learnings)
- Design-Tokens: `tokens.css`

## Mac — starten

```bash
cd studio
export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv   # echte Pipeline-Daten
npm install                                          # einmalig
npm run studio                                       # → localhost:8787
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
- Fonts aus `../fonts` (Website-Ordner im Repo)

## Stack

App Router · React 19 · TypeScript · Route Handlers für Dateisystem-Zugriff auf CatalogData.
