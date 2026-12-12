# Ingest (T004)

Rohmedien aus `inbox/` nach `work/` übernehmen — ohne Vision/QR.

## Aufruf (Mac / Werkarchiv)

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
source catalog/config/local-paths.env
source catalog/.venv/bin/activate

# Dateien nach ~/CatalogData/werkarchiv/inbox/ legen, dann:
# (z. B. aus Fotos-Album Art_Studio — siehe docs/apple-photos-export.md)
python catalog/scripts/ingest.py
python catalog/scripts/ingest.py --dry-run
python catalog/scripts/ingest.py --move          # statt kopieren
python catalog/scripts/ingest.py --collide skip
```

## Verhalten
- erkennt Image-/Video-Extensions aus `config/pipeline.yaml`
- erhält relative Unterordner von `inbox/`
- Kollisionen: `rename` (Default), `skip`, `error`
- schreibt JSONL-Manifest nach `<data-root>/manifests/ingest_*.jsonl`
- Default: **kopieren** (Originale in inbox bleiben)

## Nächster Schritt
T005 — QR-Decoder + Quarantäne.
