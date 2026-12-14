# Catalog — lokales Katalogprojekt

Persönliche Pipeline für Fotos und Timelapses auf dem Mac Mini.

- **Projekt-Home:** [PROJECT.md](PROJECT.md)
- **Plan:** [docs/plan.md](docs/plan.md)
- **Architektur:** [docs/architecture.md](docs/architecture.md)
- **Sidecars:** [docs/sidecar-spec.md](docs/sidecar-spec.md)
- **Werk-Sidecars:** [docs/work-sidecars.md](docs/work-sidecars.md)
- **Naming / WV:** [docs/naming.md](docs/naming.md)
- **Board:** [docs/board.md](docs/board.md)
- **Kickoff-Report:** [docs/reports/2026-12-05-kickoff.md](docs/reports/2026-12-05-kickoff.md)
- **Video-Meta (MOV Datum/GPS):** [docs/video-meta.md](docs/video-meta.md)
- **Überblick:** [docs/overview.md](docs/overview.md)
- **Mehrfach-Fotos / Pointer:** [docs/multi-work-photos.md](docs/multi-work-photos.md)
- **Frontal / Präsentation:** [docs/presentation.md](docs/presentation.md)
- **Reports:** [docs/reports/](docs/reports/)
- **Studio UI (Next.js, Motiv/Meta + Projektboard):** [../studio/README.md](../studio/README.md) → `npm run studio` → `http://127.0.0.1:8787`
- **Mac Neustart / Cheat-Sheet:** [docs/mac-quickstart.md](docs/mac-quickstart.md) · [../README.md](../README.md)
- **Apple Fotos / Album-Export (osxphotos):** [docs/apple-photos-export.md](docs/apple-photos-export.md) · `scripts/export_art_studio_photos.sh`
- **Stand 2026-12-09 (Studio localhost):** [docs/reports/2026-12-09-studio-localhost.md](docs/reports/2026-12-09-studio-localhost.md)
- **Laufzeiten Pipeline + Studio (2026-12-14):** [docs/reports/2026-12-14-pipeline-run-timings.md](docs/reports/2026-12-14-pipeline-run-timings.md)

## Mac Mini (empfohlen)
```bash
./catalog/scripts/bootstrap_mac.sh --with-model
source catalog/.venv/bin/activate
python catalog/scripts/board.py next
```
Details: [docs/mac-setup.md](docs/mac-setup.md)

## Ingest + IDs ohne QR
```bash
source catalog/config/local-paths.env   # auf dem Mac
source catalog/.venv/bin/activate
# Medien nach $CATALOG_DATA_ROOT/inbox/
python catalog/scripts/ingest.py
python catalog/scripts/assign_ids.py    # ID aus Dateiname → work/ready/
```
Details: [docs/ingest.md](docs/ingest.md), [docs/assign-ids.md](docs/assign-ids.md)

## Katalog (eine Datei)
```bash
python catalog/scripts/build_work_sidecars.py
# → $CATALOG_DATA_ROOT/catalog.json
# → unique Dateinamen: IMG_0614.jpeg, IMG_0614__v2.jpeg, …
```
Still/Framed/Video gruppiert; Jahr/Technik nachpflegbar in `catalog.json`.

## Nur Board (ohne Vision)
```bash
python3 -m pip install -r catalog/requirements.txt
python3 catalog/scripts/board.py report
python3 catalog/scripts/board.py next
```
