# Werk-Sidecars erzeugen

Gruppiert Still, Framed und Timelapse-Videos zu Werkverzeichnis-Einträgen.  
Metadaten (Jahr, Technik, …) sind nachpflegbar — Dateinamen bleiben stabil.

## Aufruf

```bash
cd /pfad/zu/art
source catalog/.venv/bin/activate   # optional

# Pilot-Testbilder im Repo (uploads/huemmecke-art/inbox + Timelapses)
python catalog/scripts/build_work_sidecars.py

# anderer Ordner (z. B. Mac CatalogData nach Ingest)
python catalog/scripts/build_work_sidecars.py \
  --source ~/CatalogData/werkarchiv/inbox \
  --out ~/CatalogData/werkarchiv

python catalog/scripts/build_work_sidecars.py --dry-run
```

## Ausgabe

```text
{out}/sidecars/
  MH-2024-ARTC-V02-woolhead-01.json          # Asset Still
  MH-2024-ARTC-V02-woolhead-01__framed.json  # Asset Framed
  works/
    MH-2024-ARTC-V02-woolhead-01.json        # Werk inkl. members
    _index.json
```

## Parser

`catalog/scripts/wv.py` mappt Legacy-Namen:

- `MH_artcards-scan_2024_Vol02_woolhead01.jpg` → `MH-2024-ARTC-V02-woolhead-01`
- `MH_print_red-warrior01.jpg` → `MH-PRINT-red-warrior-01` (Jahr nachpflegen)
- `martin-huemmecke_art-timelaps_5.mp4` → `MH-TL-studio-05` (Werk-Link nachpflegen)
