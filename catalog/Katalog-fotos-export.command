#!/bin/bash
# Doppelklick: exportiert Apple-Fotos-Album Art_Studio → Desktop/art/art-studio
set -euo pipefail
cd "$(dirname "$0")/.."
clear
echo "════════════════════════════════════════"
echo "  Werkarchiv — Fotos-Album exportieren"
echo "════════════════════════════════════════"
echo
bash catalog/scripts/export_art_studio_photos.sh update
echo
read -r -p "Fenster schließen mit Enter…"
