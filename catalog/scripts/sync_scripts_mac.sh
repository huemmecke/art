#!/usr/bin/env bash
# Holt die aktuellen Katalog-Skripte vom PR-Branch (wenn iCloud-Checkout hinterherhinkt).
set -euo pipefail
BRANCH="${CATALOG_BRANCH:-cursor/catalog-pipeline-board-de5c}"
BASE="https://raw.githubusercontent.com/huemmecke/art/${BRANCH}/catalog/scripts"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPTS="$ROOT/scripts"
mkdir -p "$SCRIPTS"
for f in paths.py wv.py ingest.py assign_ids.py build_work_sidecars.py qr_scan.py board.py; do
  echo "→ $f"
  curl -fsSL "$BASE/$f" -o "$SCRIPTS/$f"
done
chmod +x "$SCRIPTS"/*.py "$SCRIPTS/sync_scripts_mac.sh" 2>/dev/null || true
echo "OK: Skripte aktualisiert in $SCRIPTS"
echo "Danach:"
echo "  source catalog/config/local-paths.env   # falls vorhanden"
echo "  python catalog/scripts/build_work_sidecars.py"
