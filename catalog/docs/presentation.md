# Präsentation: Frontalbild + Gruppen-Pointer

## Frontalbild — Regel

Ein echtes Frontalmotiv ist **nicht immer** vorhanden.

1. Quelle muss **möglichst von vorne** fotografiert sein (geringe Perspektiv-Schräge).  
2. Daraus: **perspektivisch entzerren** auf exaktes Rechteck.  
3. Dann: **freistellen** (Hintergrund weg, PNG mit Alpha).  
4. Fehlt eine nahezu frontale Aufnahme → `presentation.status = unavailable`  
   (keine Schrägaufnahme als Fake-Frontal missbrauchen).

```json
"presentation": {
  "frontal_asset_id": "MH-2022-ABCD__frontal",
  "status": "ok",
  "confidence": 0.84,
  "source": "auto",
  "needs_review": false,
  "notes": "entzerrt+freigestellt aus MH-2022-ABCD (skew=0.08)",
  "metrics": { "skew": 0.08, "cover": 0.55, "fill": 0.94 }
}
```

| `status` | Bedeutung |
|---|---|
| `ok` | Nahezu frontal gefunden, entzerrt, freigestellt |
| `needs_review` | Grenzfall — in der UI prüfen |
| `unavailable` | Kein brauchbares Frontalmotiv in den Stills |

Datei: `work/ready/{work_id}__frontal.png`  
Skript: `python catalog/scripts/frontal_extract.py`  
Schwellen: `pipeline.yaml` → `presentation.max_perspective_skew` (Default `0.14`).

Manuell: Review-UI → Bild wählen → „Frontal“ (`source: manual`).

## Gruppenfoto-Pointer (`also_on`)

```json
"also_on": ["MH-2022-SHEETUID"]
```

Siehe `docs/multi-work-photos.md`.

## Review-UI

```bash
python catalog/scripts/review_ui.py
# → http://127.0.0.1:8765
```
