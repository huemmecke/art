# Lokale Vision (Qwen2.5-VL / MLX)

Nach `build_work_sidecars.py` schreibt `vision_enrich.py` **description**, **keywords** und optional **technique** in `catalog.json`.

## Voraussetzung (Mac Mini)

```bash
./catalog/scripts/bootstrap_mac.sh --with-model
# Default: ~/CatalogModels/mlx-community__Qwen2.5-VL-3B-Instruct-4bit
# Optional größer: CATALOG_VLM_REPO=mlx-community/Qwen2.5-VL-7B-Instruct-4bit
```

## Aufruf

```bash
source catalog/config/local-paths.env
source catalog/.venv/bin/activate
python catalog/scripts/vision_enrich.py
```

Optionen:

| Flag | Wirkung |
|---|---|
| `--force` | Auch Werke mit bestehender Beschreibung neu |
| `--limit N` | Nur N Werke (Smoke-Test) |
| `--work-id IMG_0654` | Nur diese ID (mehrfach möglich) |
| `--dry-run` | Preview/Prompt-Pfad ohne Schreiben |
| `--require` | Abbruch wenn MLX/Modell fehlen |
| `--mock` | Platzhalter ohne Modell (Tests) |

## Pipeline

`reset_and_rerun.sh` und `Katalog-starten.command` rufen Vision nach dem Katalog-Bau auf. Fehlt das Modell, wird übersprungen (catalog.json bleibt).

## Merge-Regeln

- Leere `description`/`keywords`/`title` werden befüllt
- Vorhandene (manuell gepflegte) Werte bleiben erhalten, außer `--force`
- `technique` nur gesetzt, wenn bisher leer → `source: vision`, `needs_review: true`
- Report: `$CATALOG_DATA_ROOT/reports/vision_*.json`
- Previews: `$CATALOG_DATA_ROOT/derivatives/preview/{work_id}.jpg`

## Sinnvolle Dateinamen (Interim)

Nach Vision:

```bash
python catalog/scripts/apply_vision_ids.py          # schreibt um
python catalog/scripts/apply_vision_ids.py --dry-run
```

`IMG_0614` → z. B. `MH-TEMP-artc-hase-roter-hut` unter `work/ready/{id}/`.  
Jahr/Volumen fehlen oft noch → bewusst `MH-TEMP-…` bis Review; kanonisch später `MH-{JAHR}-{WG}-…`.
