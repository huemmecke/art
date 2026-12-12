#!/usr/bin/env bash
# Sortiert einen neuen osxphotos-Export gegen die erste Runde (per SHA-256-Inhalt).
# Neu → bilder_neu / video_neu; schon vorhanden → input_schon_vorhanden.
#
# Usage (Defaults = Desktop/art-Layout):
#   bash catalog/scripts/sort_new_export_vs_original.sh
#   bash catalog/scripts/sort_new_export_vs_original.sh \
#     /Users/.../Desktop/art/input \
#     /Users/.../Desktop/art/bilder_original \
#     /Users/.../Desktop/art/video_original
set -euo pipefail

ART_ROOT="${ART_ROOT:-/Users/martinhuemmecke/Desktop/art}"
INPUT="${1:-$ART_ROOT/input}"
ORIG_IMG="${2:-$ART_ROOT/bilder_original}"
ORIG_VID="${3:-$ART_ROOT/video_original}"
NEU_IMG="${4:-$ART_ROOT/bilder_neu}"
NEU_VID="${5:-$ART_ROOT/video_neu}"
ALT="${6:-$ART_ROOT/input_schon_vorhanden}"

if [[ ! -d "$INPUT" ]]; then
  echo "Input-Ordner fehlt: $INPUT" >&2
  exit 1
fi
if [[ ! -d "$ORIG_IMG" ]]; then
  echo "Bilder-Original fehlt: $ORIG_IMG" >&2
  exit 1
fi
if [[ ! -d "$ORIG_VID" ]]; then
  echo "Video-Original fehlt: $ORIG_VID" >&2
  exit 1
fi

mkdir -p "$NEU_IMG" "$NEU_VID" "$ALT"

INDEX="$(mktemp)"
cleanup() { rm -f "$INDEX"; }
trap cleanup EXIT

echo "==> Index aus Runde 1 …"
echo "    Bilder: $ORIG_IMG"
echo "    Videos: $ORIG_VID"
find "$ORIG_IMG" "$ORIG_VID" -type f -print0 \
  | xargs -0 shasum -a 256 \
  | awk '{print $1}' \
  | sort -u > "$INDEX"
echo "    $(wc -l < "$INDEX" | tr -d ' ') eindeutige Hashes"

echo "==> Vergleiche $INPUT …"
find "$INPUT" -maxdepth 1 -type f -print0 | while IFS= read -r -d '' f; do
  sum="$(shasum -a 256 "$f" | awk '{print $1}')"
  base="$(basename "$f")"
  ext="${base##*.}"
  ext_lc="$(printf '%s' "$ext" | tr '[:upper:]' '[:lower:]')"
  if grep -qx "$sum" "$INDEX"; then
    mv "$f" "$ALT/"
  else
    case "$ext_lc" in
      mov|mp4|m4v|avi)
        mv "$f" "$NEU_VID/"
        ;;
      *)
        mv "$f" "$NEU_IMG/"
        ;;
    esac
  fi
done

neu_img="$(find "$NEU_IMG" -type f | wc -l | tr -d ' ')"
neu_vid="$(find "$NEU_VID" -type f | wc -l | tr -d ' ')"
alt_n="$(find "$ALT" -type f | wc -l | tr -d ' ')"

echo
echo "==> fertig"
echo "    neu Bilder: $neu_img  → $NEU_IMG"
echo "    neu Videos: $neu_vid  → $NEU_VID"
echo "    schon da:   $alt_n  → $ALT"
echo
echo "Danach Bilder:"
echo "  bash catalog/scripts/heic_jpg_to_jpg.sh \"$NEU_IMG\" \"$ART_ROOT/bilder_jpg\""
