#!/bin/bash
# Doppelklick: exportiert Apple-Fotos-Album Art_hooks → Desktop/art/art_hooks
set -euo pipefail
cd "$(dirname "$0")/.."
clear
echo "════════════════════════════════════════"
echo "  Werkarchiv — Album Art_hooks exportieren"
echo "════════════════════════════════════════"
echo
bash catalog/scripts/export_art_hooks_photos.sh update
echo
read -r -p "Fenster schließen mit Enter…"
