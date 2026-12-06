# Werk-Sidecars erzeugen

Gruppiert Still, Framed und Timelapse-Videos zu Werkverzeichnis-Einträgen.  
Metadaten (Jahr, Technik, …) sind nachpflegbar — Dateinamen bleiben stabil.

## Aufruf

```bash
cd /pfad/zu/werkarchiv   # oder art-Repo
source catalog/.venv/bin/activate
source catalog/config/local-paths.env   # setzt CATALOG_DATA_ROOT

# Skripte vom Branch nachziehen (falls Datei fehlt):
curl -fsSL https://raw.githubusercontent.com/huemmecke/art/cursor/catalog-pipeline-board-de5c/catalog/scripts/sync_scripts_mac.sh | bash
# oder einzeln:
# curl -fsSL …/wv.py -o catalog/scripts/wv.py
# curl -fsSL …/build_work_sidecars.py -o catalog/scripts/build_work_sidecars.py

# Nach Ingest: liest $CATALOG_DATA_ROOT/work, schreibt sidecars dorthin
python catalog/scripts/build_work_sidecars.py

# explizit:
python catalog/scripts/build_work_sidecars.py \
  --source ~/CatalogData/werkarchiv/work \
  --out ~/CatalogData/werkarchiv

python catalog/scripts/build_work_sidecars.py --dry-run
```

Kamera-Dateien (`IMG_0659`, `IMG_0659 (2)`) werden als eine Werk-Gruppe mit `__vN` erkannt.  
Finale WV-IDs (`MH-2024-ARTC-…`) kommen später per Rename (T013).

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
