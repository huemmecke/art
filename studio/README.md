# Werkarchiv Studio

Backend-UI **neben der Website** für:

1. **Katalog** — Motive aus `catalog.json`, alle Bilder/Videos, EXIF/Capture, editierbare Meta (`also_on`, Frontal, Titel, …)
2. **Projektboard** — Phasen, Milestones, Testphasen, Todos, Learnings, Konstanten, Reports/Tickets
3. **Design-Tokens** — `tokens.css` (an Website angelehnt, zentral änderbar)

Architektur-Grafik: Cursor-Canvas + `docs/architecture.md`.

## Start (Mac)

```bash
# Data-Root wie Pipeline
export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv

# Doppelklick oder:
chmod +x studio/Katalog-studio.command
open studio/Katalog-studio.command

# oder:
python3 studio/app.py
# → http://127.0.0.1:8787
```

Benötigt PyYAML (`pip install pyyaml`). Fonts kommen aus dem Website-Ordner `fonts/`.

## Tokens

Alle Studio-Farben/Typo/Abstände: `studio/tokens.css`.  
Website bleibt in `styles.css`; Tokens spiegeln `--bg` / `--ink` / `--accent` / Space Grotesk.

## API (lokal)

| Route | Zweck |
|---|---|
| `GET /api/catalog` | Werke |
| `POST /api/work` | Meta speichern |
| `GET /api/plan` | `project/plan.yaml` |
| `GET /api/reports` / `tickets` | Repo-Docs |
| `GET /media?path=` | Datei unter Data-Root |

Die ältere Review-UI (`catalog/scripts/review_ui.py`, Port 8765) bleibt für schnelle Korrekturen; Studio ist die erweiterte Oberfläche.
