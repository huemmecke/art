# Präsentation: Frontalbild + Gruppen-Pointer

## Frontalbild (`presentation`)

Basis für Website, Wechselrahmen, Artprints. **Eine** kanonische Frontalansicht pro Werk.

```json
"presentation": {
  "frontal_asset_id": "MH-2022-ABCD__frontal",
  "status": "ok",
  "confidence": 0.82,
  "source": "auto",
  "needs_review": false,
  "notes": ""
}
```

| `status` | Bedeutung |
|---|---|
| `ok` | Frontal abgeleitet oder manuell gesetzt |
| `needs_review` | Kandidat unsicher — UI prüfen |
| `unavailable` | Keine sinnvolle Entzerrung möglich |

Datei: `work/ready/{work_id}__frontal.jpg` (flach).  
Skript: `catalog/scripts/frontal_extract.py` (OpenCV Quad → Warp).  
EXIF/Capture vom Quellbild soweit möglich übernehmen; Katalog-Meta bleibt in `catalog.json`.

Manuell in der Review-UI: anderes Still als Frontal markieren (`source: manual`).

## Gruppenfoto-Pointer (`also_on`)

```json
"also_on": ["MH-2022-SHEETUID"]
```

- Gruppenfoto = eigene `work_id` (wie jedes Werk)
- Einzelwerk zeigt mit `also_on` auf die Sheet-ID
- Pflege: Review-UI oder manuell in `catalog.json`
- Pipeline **erhält** gesetzte Pointer beim Neu-Lauf

Siehe auch `docs/multi-work-photos.md`.

## Review-UI

```bash
python catalog/scripts/review_ui.py
# → http://127.0.0.1:8765
```

Sichten, `also_on` setzen, Frontal wählen, Beschreibung/Keywords korrigieren, Capture-Meta lesen.
