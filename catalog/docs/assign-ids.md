# IDs ohne QR

Für Batches **ohne** QR-Codes (aktueller Default).

## Aufruf

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
source catalog/config/local-paths.env
source catalog/.venv/bin/activate

# nach ingest.py:
python catalog/scripts/assign_ids.py --dry-run
python catalog/scripts/assign_ids.py
```

## Ergebnis
- `work/ready/{asset_id}.jpeg` — ID aus Dateiname (`IMG_0614 (2)` → `IMG_0614-2`)
- `sidecars/{asset_id}.json` — Draft, `qr_ok: false`, Flag `id_from_filename`
- Manifest unter `manifests/assign_*.jsonl`

QR-Scan (`qr_scan.py`) bleibt für später, wenn Codes auf den Arbeiten sind.
