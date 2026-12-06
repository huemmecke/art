#!/bin/bash
# Doppelklick: Review-UI im Browser (Sichten / Korrigieren).
set -euo pipefail

cd "$(dirname "$0")"
CATALOG_DIR="$(pwd)"
PROJECT="$(cd .. && pwd)"

clear
echo "════════════════════════════════════════"
echo "  Werkarchiv — Review-UI"
echo "════════════════════════════════════════"

# shellcheck disable=SC1091
[[ -f "$CATALOG_DIR/config/local-paths.env" ]] && source "$CATALOG_DIR/config/local-paths.env"
# shellcheck disable=SC1091
[[ -f "$CATALOG_DIR/.venv/bin/activate" ]] && source "$CATALOG_DIR/.venv/bin/activate"

export CATALOG_DATA_ROOT="${CATALOG_DATA_ROOT:-$HOME/CatalogData/werkarchiv}"
cd "$PROJECT"

echo "Öffne http://127.0.0.1:8765"
echo "Beenden: Ctrl+C"
echo
python catalog/scripts/review_ui.py
