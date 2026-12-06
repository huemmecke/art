# Mehrere Zeichnungen in einem Foto

Manchmal liegt **mehr als ein Werk** auf demselben Foto (Tisch, Wand, Scan-Stapel).  
Das ist **kein** Varianten-Fall (`__vN`) und **kein** Grund, alles zu einer `work_id` zu mergen.

## Prinzip

| Ebene | Was | ID |
|---|---|---|
| **Aufnahme** | das Mehrfach-Foto (Dokument) | eigene Asset-ID, Rolle `sheet` |
| **Werk** | jede einzelne Zeichnung | eigene `work_id` (unique pro Künstler) |
| **Crop** | Ausschnitt aus dem Sheet | Still unter dem jeweiligen Werk |

Meta (Titel, Keywords, Jahr, Ort) bleibt in `catalog.json` — nie im Dateinamen.

## Katalog-Modell (Soll)

```json
{
  "work_id": "MH-2022-A1B2C3D4",
  "members": {
    "stills": [
      {
        "asset_id": "MH-2022-A1B2C3D4",
        "path": "work/ready/MH-2022-A1B2C3D4/MH-2022-A1B2C3D4.jpg",
        "role": "still",
        "derived_from": {
          "sheet_asset_id": "IMG_1200",
          "region": { "x": 0.05, "y": 0.10, "w": 0.40, "h": 0.55 },
          "unit": "norm"
        }
      }
    ],
    "sheets": [],
    "videos": []
  }
}
```

Das Quellfoto selbst als Sheet-Werk oder orphan Asset:

```json
{
  "work_id": "IMG_1200",
  "catalog": { "work_group": "SHEET", "title": "" },
  "members": {
    "stills": [],
    "sheets": [
      {
        "asset_id": "IMG_1200",
        "path": "work/ready/IMG_1200/IMG_1200.jpg",
        "role": "sheet",
        "contains_works": ["MH-2022-A1B2C3D4", "MH-2022-E5F6G7H8"]
      }
    ]
  },
  "enrichment": {
    "multi_work": true,
    "multi_work_needs_review": true,
    "notes": "Mehrere Werke auf einer Aufnahme — Crops zuordnen"
  }
}
```

`region` = normalisierte Bounding-Box (`0–1` relativ zur Bildbreite/-höhe), damit Resolution-Wechsel egal ist.

## Pipeline-Stufen

1. **Erkennen / Flaggen**  
   Vision oder manuell: `multi_work: true`, grobe Anzahl.  
   Solche Fotos **nicht** per ORB mit Einzelwerken zu einer ID mergen.

2. **Regionen**  
   Zuerst manuell oder halbautomatisch (Rechtecke). Später optional Detektor.  
   Unsichere → `multi_work_needs_review`.

3. **Crops erzeugen**  
   Ableitung nach `derivatives/crops/` bzw. direkt als Still nach `work/ready/{work_id}/`.  
   Sheet-Original bleibt erhalten.

4. **Zuordnung**  
   - Crop → bestehendes Werk (wenn Motiv schon katalogisiert), oder  
   - neues `MH-{JAHR}-{UID}` aus Crop-Hash + Capture-Datum des Sheets.

5. **Vision**  
   Beschreibung/Keywords **pro Crop/Werk**, nicht pauschal über das ganze Sheet.

## Was bewusst nicht

- Sheet als „ein Werk“ mit allen Motiven in einer Description
- Visuelles Mergen Sheet ↔ Einzelaufnahme nur weil Kraftkarton/Hintergrund ähnlich ist
- Meta-Slugs im Dateinamen (`…-links-hase-rechts-hut`)

## Operativ (jetzt, ohne Automatik)

1. Mehrfachfotos in Inbox belassen oder Unterordner `inbox/sheets/` (Konvention).
2. Nach Ingest: in `catalog.json` am Eintrag `enrichment.multi_work: true` setzen.
3. Crops manuell (Vorschau) exportieren und als eigene Dateien wieder in `inbox/` legen — Pipeline behandelt sie wie normale Stills.
4. Sheet-Eintrag später mit `contains_works` verknüpfen (Ticket T017).

## Abgrenzung zur bestehenden Gruppierung

| Fall | Behandlung |
|---|---|
| Mehrere Fotos **derselben** Zeichnung | eine `work_id`, `__vN` / ORB-Cluster |
| **Ein** Foto, **mehrere** Zeichnungen | Sheet + N Werke + Crops |
| Ausschnitt-Foto einer Zeichnung | Variante desselben Werks (bestehende ORB/Crop-Logik) |
