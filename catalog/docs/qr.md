# QR-Scan (T005)

Liest QR-Codes aus Bildern in `work/`.

## Ergebnis
| Status | Ziel |
|---|---|
| `ok` | `work/ready/{asset_id}.ext` + Draft-Sidecar `sidecars/{asset_id}.json` |
| `qr_missing` | `quarantine/qr_missing/` |
| `qr_ambiguous` | `quarantine/qr_ambiguous/` |
| `qr_invalid` | `quarantine/qr_invalid/` |
| `error` | `quarantine/error/` |

Bereits unter `work/ready/` liegende Dateien werden übersprungen.

## Aufruf

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
source catalog/config/local-paths.env
source catalog/.venv/bin/activate
python catalog/scripts/qr_scan.py --dry-run
python catalog/scripts/qr_scan.py
python catalog/scripts/qr_scan.py --limit 5
```

## Hinweis
Fotos ohne QR landen bewusst in Quarantäne — das ist kein Absturz, sondern Review.
