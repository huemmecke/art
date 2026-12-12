# Katalog erzeugen (`catalog.json`)

Ein Lauf gruppiert Still/Framed/Video, schreibt **eine** `catalog.json` und benennt Dateien auf unique IDs um.

## Aufruf (Mac)

```bash
cd ~/Library/Mobile\ Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv
# Skripte aktuell halten (Commit-SHA):
BASE=https://raw.githubusercontent.com/huemmecke/art/cursor/catalog-pipeline-board-de5c/catalog/scripts
mkdir -p catalog/scripts
for f in paths.py wv.py build_work_sidecars.py; do
  curl -fsSL "$BASE/$f" -o "catalog/scripts/$f"
done

source catalog/config/local-paths.env
source catalog/.venv/bin/activate
python catalog/scripts/build_work_sidecars.py
# → $CATALOG_DATA_ROOT/catalog.json
# → work/IMG_0614.jpeg, work/IMG_0614__v2.jpeg, …
```

```bash
python catalog/scripts/build_work_sidecars.py --dry-run
python catalog/scripts/build_work_sidecars.py --no-rename   # nur JSON
python catalog/scripts/build_work_sidecars.py --split       # + Einzel-JSONs
```

## Gruppierung

1. **Dateiname:** `IMG_0614` + `IMG_0614 (2)` → dieselbe Gruppe  
2. **Visuell (ORB + Homographie):** andere `IMG_*` mit gleichem Motiv/Ausschnitt → zusammengeführt  
3. **Rename (flach):** `work/ready/{work_id}.jpeg`, `{work_id}__v1.jpeg`, `{work_id}.mov`, …

```bash
python catalog/scripts/build_work_sidecars.py            # visual an
python catalog/scripts/build_work_sidecars.py --no-visual # nur Dateiname
```

## Ergebnis

| Vorher | Nachher |
|---|---|
| `IMG_0614 (2).jpeg` | `work/ready/IMG_0614__v1.jpeg` |
| `IMG_0655.jpeg` (Ausschnitt von 0654) | `work/ready/IMG_0654__v1.jpeg` |
| `IMG_3736.mov` | `work/ready/IMG_3736.mov` (später `MH-{JAHR}-{UID}.mov`) |
| viele Sidecars | **eine** `catalog.json` |

Jahr/Technik bleiben in der Katalogdatei nachpflegbar.

## Vision + IDs danach

```bash
python catalog/scripts/vision_enrich.py
# → description/keywords in catalog.json (lokal Qwen2.5-VL)

python catalog/scripts/assign_work_ids.py
# → MH-{JAHR}-{UID}; Still-EXIF / Video-QuickTime → creation_year + capture.*
```

Videos (MOV) wie Bilder: flach `work/ready/{id}.mov`. Datum/GPS: `docs/video-meta.md`.  
Vision: `docs/vision.md`.
