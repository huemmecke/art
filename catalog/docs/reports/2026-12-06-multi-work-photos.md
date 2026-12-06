# Statusreport — Mehrfach-Fotos 2026-12-06 (Europe/Berlin)

## Verdict

Mehrere Zeichnungen auf einem Foto sind **keine Varianten eines Werks**. Systematik: **Sheet-Aufnahme + Crops → je eigene `work_id`**, verknüpft über Regionen / `contains_works`.

## Festgehalten

- Spec: `docs/multi-work-photos.md`
- Ticket: **T017** (todo, M4)
- Kurzfristig manuell: Sheet flaggen, Crops erneut in `inbox/`, Pipeline wie Einzelbilder

## Nächster Bau (T017)

1. `multi_work`-Flag (Vision oder manuell)
2. Sheets von ORB-Merge mit Einzelwerken ausschließen
3. Crop-Ableitung + Zuordnung in `catalog.json`
