#!/bin/bash
# Doppelklick auf dem Mac: startet Werkarchiv Studio (Katalog + Projektboard).
set -euo pipefail
cd "$(dirname "$0")/.."
export CATALOG_DATA_ROOT="${CATALOG_DATA_ROOT:-$HOME/CatalogData/werkarchiv}"
PORT="${STUDIO_PORT:-8787}"
echo "Werkarchiv Studio → http://127.0.0.1:${PORT}"
echo "  CATALOG_DATA_ROOT=$CATALOG_DATA_ROOT"
python3 studio/app.py --port "$PORT"
