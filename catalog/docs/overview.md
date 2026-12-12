# Werkarchiv-Katalog — Überblick

Lokale Pipeline auf dem Mac Mini für Fotos und Videos der Werke (Martin Hümmecke, Präfix `MH`).

## Eine Wahrheit

| Was | Wo |
|---|---|
| Katalog + Meta + Pointer | `~/CatalogData/werkarchiv/catalog.json` |
| Medien (flach) | `~/CatalogData/werkarchiv/work/ready/{id}.ext` |
| Modelle (Qwen) | `~/CatalogModels/…` |
| Code | iCloud `…/werkarchiv/catalog/` (sync vom GitHub-PR) |
| Studio UI (Next.js) | iCloud `…/werkarchiv/studio/` → `npm run studio` → :8787 |
| Apple-Album → Desktop | [apple-photos-export.md](apple-photos-export.md) · `export_art_studio_photos.sh` |
| Neustart-Cheat-Sheet | [mac-quickstart.md](mac-quickstart.md) · Root-`README.md` |
| Archiv-Konstanten (AAT + WG) | [archive-profile.md](archive-profile.md) · `config/archives/mh.yaml` |

**Dateiname = ID only.** Titel, Keywords, Datum, GPS, `also_on`, Frontal → nur JSON.

## Pipeline-Kette

```text
inbox/
  → ingest.py
  → build_work_sidecars.py     # Gruppen + flat ready/ (+ MOV)
  → vision_enrich.py           # Qwen2.5-VL-3B lokal
  → assign_work_ids.py         # MH-{JAHR}-{UID}, Capture-Meta
  → frontal_extract.py         # __frontal.jpg + presentation.*
```

Gruppierung: Dateiname + OpenCV (ORB/Homographie/Crop) — **kein** LLM.  
Vision: nur Text.  
Pointer Gruppenfoto: `also_on` (manuell / Review-UI).

## Starter

| Aktion | Befehl / Datei |
|---|---|
| Scripts aktualisieren | `export CATALOG_SCRIPTS_REF=…` + `sync_scripts_mac.sh` |
| Studio UI nachziehen | `bash catalog/scripts/sync_studio_mac.sh` (siehe [../studio/README.md](../../studio/README.md)) |
| Studio starten | `CATALOG_DATA_ROOT=~/CatalogData/werkarchiv` + `cd studio && npm run studio` → :8787 |
| Fotos-Album export | `bash catalog/scripts/export_art_studio_photos.sh` oder `Katalog-fotos-export.command` |
| Voller Reset | `bash catalog/scripts/reset_and_rerun.sh` oder `Katalog-reset-starten.command` |
| Inkrementell | `Katalog-starten.command` |
| Sichten/Korrigieren | `python catalog/scripts/review_ui.py` → http://127.0.0.1:8765 |
| Nur Frontal neu | `python catalog/scripts/frontal_extract.py` |

## Wichtige Felder in `catalog.json`

- `catalog.*` — Titel, Beschreibung, Keywords, Technik  
- `creation_year` / `capture` — EXIF oder QuickTime  
- `also_on` — Pointer auf Gruppenfoto-`work_id`  
- `presentation` — Frontal-Asset, Status, Confidence  
- `members.stills[].role` — `still` \| `frontal` \| …  

Details: `sidecar-spec.md`, `presentation.md`, `multi-work-photos.md`, `video-meta.md`, `vision.md`.
