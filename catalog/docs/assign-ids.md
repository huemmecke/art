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
Zusammengehörige Dateien werden **gruppiert**:

| Dateiname | group_id | Rolle | asset_id |
|---|---|---|---|
| `IMG_0614.jpeg` | `IMG_0614` | primary ★ | `IMG_0614` |
| `IMG_0614 (1).jpeg` | `IMG_0614` | variant | `IMG_0614__v1` |
| `IMG_0614 (2).jpeg` | `IMG_0614` | variant | `IMG_0614__v2` |

Ablage:
- `work/ready/{group_id}/…` — alle Aufnahmen einer Gruppe in einem Ordner
- `sidecars/{asset_id}.json` — inkl. `group.members`
- `sidecars/groups/{group_id}.json` — Gruppenindex
- Manifest unter `manifests/assign_*.jsonl`

QR-Scan (`qr_scan.py`) bleibt für später. Ähnlichkeits-Grouping (CLIP) kann ergänzt werden, wenn Dateinamen nicht reichen.
