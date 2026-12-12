#!/bin/bash
# Doppelklick: HEIC/JPG → JPG max Qualität (Default: Desktop/art/art_hooks)
set -euo pipefail
cd "$(dirname "$0")/.."
SRC="${ART_JPG_SRC:-/Users/martinhuemmecke/Desktop/art/art_hooks}"
clear
echo "════════════════════════════════════════"
echo "  Werkarchiv — HEIC/JPG → JPG"
echo "════════════════════════════════════════"
echo "Quelle: $SRC"
echo "Ziel:   ${SRC}_jpg  (max Qualität, gleiche Größe)"
echo
bash catalog/scripts/heic_jpg_to_jpg.sh "$SRC"
echo
read -r -p "Fenster schließen mit Enter…"
