# Agent rules — huemmecke/art

## Werk-IDs (Katalog)

1. **Unique pro Künstler:** Jede `work_id` / Datei-ID ist im Namensraum des Künstlers eindeutig. Präfix = Künstlerkürzel (Martin Hümmecke: `MH`). Keine ID darf zweimal vorkommen (inkl. Varianten nur als `{id}__vN`).
2. **Dateiname = ID, nicht Metadaten:** Titel, Beschreibung, Keywords, Technik, Entstehungsdatum gehören in `catalog.json` (bzw. Work-Sidecar) — **nicht** als Slug in den Dateinamen.
3. **Auto-ID für Kamera-Batches:** `MH-{JAHR}-{UID}` — Jahr aus Still-EXIF (`DateTimeOriginal`) oder Video-QuickTime (`creationdate`); sonst Datei-mtime. UID = stabiler Inhaltshash der Primary-Datei (Still, sonst Video). Ort (`capture.location`) und Gerät ebenfalls nur in `catalog.json`.
4. **Kanonische WV-IDs** (wenn Werkgruppe/Titel klar): `MH-{JAHR}-{WG}[-{VOL}]-{SLUG}[-{NR}]` — siehe `catalog/docs/naming.md`.
5. **Ein Werk = eine ID;** mehrere Aufnahmen = `__v1`, `__v2`, … **flach** in `work/ready/` (kein Unterordner pro Werk).

## Datenorte (Mac)

- Eingang: `~/CatalogData/werkarchiv/inbox/`
- Ausgang: `~/CatalogData/werkarchiv/work/ready/{work_id}.ext` (Bilder + MOV + `{id}__frontal.jpg`)
- Katalog/Sidecar: `~/CatalogData/werkarchiv/catalog.json` (`also_on`, `presentation`, Capture)
- Review-UI: `python catalog/scripts/review_ui.py` (:8765)
- Studio (Next.js localhost): `…/werkarchiv/studio` (ggf. `bash catalog/scripts/sync_studio_mac.sh`) → `npm run studio` → http://127.0.0.1:8787 — Tokens `studio/tokens.css`
- Überblick: `catalog/docs/overview.md` · Architektur Studio: `studio/docs/architecture.md`
