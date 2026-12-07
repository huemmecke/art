# Werkarchiv Studio (Next.js)

Lauffähige App **neben der Website** für:

1. **Katalog** — Motive aus `catalog.json`, alle Bilder/Videos, EXIF/Capture, editierbare Meta
2. **Projektboard** — Phasen, Milestones, Tests, Todos, Learnings, Konstanten, Reports/Tickets
3. **Design-Tokens** — `tokens.css` (an Website angelehnt, zentral änderbar)

Architektur: Cursor-Canvas + `docs/architecture.md`.

## Start (Mac)

```bash
cd studio   # bzw. Repo-Root/studio im werkarchiv-Checkout
export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv

npm install          # einmalig
npm run dev          # → http://127.0.0.1:8787

# oder Doppelklick:
open Katalog-studio.command
```

Produktion lokal:

```bash
npm run build && npm start
```

Optional: `.env.local` mit `CATALOG_DATA_ROOT=...` (siehe `.env.example`).

## Stack

- Next.js 15 (App Router) + React 19 + TypeScript
- Route Handlers lesen/schreiben `$CATALOG_DATA_ROOT/catalog.json`
- Fonts aus dem Website-Ordner `../fonts` via `/site-fonts/...`
- Plan: `project/plan.yaml`

## Routen

| Pfad | Zweck |
|---|---|
| `/katalog` | Motiv-Grid |
| `/katalog/[id]` | Detail + Meta-Editor |
| `/projekt` | Board |
| `/architektur` | Kurzüberblick |
| `/api/catalog` · `/api/work` · `/api/plan` · `/api/media` | Backend |

## Tokens

Alle Farben/Typo/Abstände: `tokens.css`. Website bleibt in `../styles.css`.

## Legacy

Die frühere Python-Einzelseite liegt unter `legacy/` (Port-kompatible Referenz). Aktiver Einstieg ist Next.js.
