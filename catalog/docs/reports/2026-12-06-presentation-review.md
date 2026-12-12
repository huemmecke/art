# Statusreport — Frontal + Review-UI 2026-12-06 (Europe/Berlin)

## Verdict

Pipeline um **Gruppen-Pointer**, **Frontal-Extrakt** und **lokale Review-UI** ergänzt. Doku: `docs/overview.md`.

## Neu

| Teil | Ticket | Einstieg |
|---|---|---|
| `also_on` erhalten/umbiegen | T017 | Review-UI / catalog.json |
| `frontal_extract.py` | T018 | `{id}__frontal.jpg` + `presentation.*` |
| `review_ui.py` | T019 | http://127.0.0.1:8765 |
| Doppelklick | — | `Katalog-review.command` |

## UI-Umsetzung

Lokaler Server auf dem Mac (liest `CatalogData`). Kein Cloud-Publish nötig für Private-Medien. Später optional Web-Export.

## Nächster Sync

Scripts inkl. `frontal_extract.py` / `review_ui.py` via `sync_scripts_mac.sh` (Commit-SHA pinnen).
