#!/bin/bash
# Doppelklick: Ausgaben löschen, dann Ingest + Katalog neu.
set -euo pipefail

cd "$(dirname "$0")"
CATALOG_DIR="$(pwd)"
PROJECT="$(cd .. && pwd)"

clear
echo "════════════════════════════════════════"
echo "  Werkarchiv — Reset + Katalog neu"
echo "════════════════════════════════════════"
echo "Projekt: $PROJECT"
echo
echo "Löscht catalog.json, sidecars/, manifests/, derivatives/, …"
echo "und work/ (wenn inbox Dateien hat), dann Neuaufbau."
echo
read -r -p "Weiter mit Enter, Abbruch mit Ctrl+C…"

# shellcheck disable=SC1091
[[ -f "$CATALOG_DIR/config/local-paths.env" ]] && source "$CATALOG_DIR/config/local-paths.env"
# shellcheck disable=SC1091
[[ -f "$CATALOG_DIR/.venv/bin/activate" ]] && source "$CATALOG_DIR/.venv/bin/activate"

export CATALOG_DATA_ROOT="${CATALOG_DATA_ROOT:-$HOME/CatalogData/werkarchiv}"

cd "$PROJECT"
bash catalog/scripts/reset_and_rerun.sh

echo
read -r -p "Fenster schließen mit Enter…"
