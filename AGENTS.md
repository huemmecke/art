# Agent rules — huemmecke/art

## Werk-IDs (Katalog)

1. **Unique pro Künstler:** Jede `work_id` / Datei-ID ist im Namensraum des Künstlers eindeutig. Präfix = Künstlerkürzel (Martin Hümmecke: `MH`). Keine ID darf zweimal vorkommen (inkl. Varianten nur als `{id}__vN`).
2. **Dateiname = ID, nicht Metadaten:** Titel, Beschreibung, Keywords, Technik, Entstehungsdatum gehören in `catalog.json` (bzw. Work-Sidecar) — **nicht** als Slug in den Dateinamen.
3. **Auto-ID für Kamera-Batches:** `MH-{JAHR}-{UID}` — Jahr aus Still-EXIF (`DateTimeOriginal`) oder Video-QuickTime (`creationdate`); sonst Datei-mtime. UID = stabiler Inhaltshash der Primary-Datei (Still, sonst Video). Ort (`capture.location`) und Gerät ebenfalls nur in `catalog.json`.
4. **Kanonische WV-IDs** (wenn Werkgruppe/Titel klar): `MH-{JAHR}-{WG}[-{VOL}]-{SLUG}[-{NR}]` — siehe `catalog/docs/naming.md`. Kontrollierte Felder (Objekttyp, Material, Technik, WG): `catalog/config/archives/mh.yaml` — siehe `catalog/docs/archive-profile.md`.
5. **Ein Werk = eine ID;** mehrere Aufnahmen = `__v1`, `__v2`, … **flach** in `work/ready/` (kein Unterordner pro Werk).

## Datenorte (Mac)

- Eingang: `~/CatalogData/werkarchiv/inbox/`
- Ausgang: `~/CatalogData/werkarchiv/work/ready/{work_id}.ext` (Bilder + MOV + `{id}__frontal.jpg`)
- Katalog/Sidecar: `~/CatalogData/werkarchiv/catalog.json` (`also_on`, `presentation`, Capture)
- Review-UI: `python catalog/scripts/review_ui.py` (:8765)
- Studio (Next.js): `…/werkarchiv/studio` + `CATALOG_DATA_ROOT=~/CatalogData/werkarchiv` → `npm run studio` → http://127.0.0.1:8787
- Apple Fotos Export: `bash catalog/scripts/export_art_studio_photos.sh` · Docs `catalog/docs/apple-photos-export.md`
- Neustart / Cheat-Sheet: Root-`README.md`, `catalog/docs/mac-quickstart.md`
- Stand Weiterarbeit: `catalog/docs/reports/2026-12-09-studio-localhost.md`
- Überblick: `catalog/docs/overview.md` · Architektur Studio: `studio/docs/architecture.md`

## Mac-Layout für Agents

- iCloud-`werkarchiv` ist oft **kein** Git-Clone (`git pull` scheitert). Code kommt von Branch `cursor/catalog-pipeline-board-de5c` via `sync_studio_mac.sh` / Clone+rsync.
- Echte Motive nur lokal mit `CATALOG_DATA_ROOT`; ohne `catalog.json` → Demo-Fixture.
- zsh: keine Paste-Kommentare mit `1)` (parse error).
- PR: https://github.com/huemmecke/art/pull/8
