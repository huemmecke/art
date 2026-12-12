#!/usr/bin/env bash
# HEIC/HEIF/JPEG → JPEG, maximale Qualität, unveränderte Pixelgröße (kein Resize).
# Mac: nutzt sips. Fallback: ImageMagick (magick/convert).
# Kompatibel mit macOS Bash 3.2 (kein declare -A).
#
# Usage:
#   bash catalog/scripts/heic_jpg_to_jpg.sh /Users/martinhuemmecke/Desktop/art/art_hooks
#   bash catalog/scripts/heic_jpg_to_jpg.sh /path/in /path/out
#
# Docs: catalog/docs/apple-photos-export.md
set -euo pipefail

SRC="${1:-}"
DST="${2:-}"

if [[ -z "$SRC" ]]; then
  echo "Usage: $0 <Quellordner> [Zielordner]" >&2
  echo "Beispiel: $0 /Users/martinhuemmecke/Desktop/art/art_hooks" >&2
  exit 2
fi

if [[ ! -d "$SRC" ]]; then
  echo "Quellordner fehlt: $SRC" >&2
  exit 1
fi

SRC="$(cd "$SRC" && pwd)"
if [[ -z "$DST" ]]; then
  DST="${SRC}_jpg"
fi
mkdir -p "$DST"
DST="$(cd "$DST" && pwd)"

export PATH="${HOME}/.local/bin:/opt/homebrew/bin:/usr/local/bin:${PATH}"

have_sips=0
have_magick=0
command -v sips >/dev/null 2>&1 && have_sips=1
if command -v magick >/dev/null 2>&1 || command -v convert >/dev/null 2>&1; then
  have_magick=1
fi

if [[ "$have_sips" -eq 0 && "$have_magick" -eq 0 ]]; then
  echo "Weder sips noch ImageMagick gefunden." >&2
  exit 1
fi

echo "==> Quelle: $SRC"
echo "==> Ziel:   $DST"
if [[ "$have_sips" -eq 1 ]]; then
  echo "==> Tool:   sips (formatOptions best, keine Größenänderung)"
else
  echo "==> Tool:   ImageMagick (-quality 100, keine Größenänderung)"
fi
echo

ok=0
skip=0
fail=0

to_jpeg() {
  local in="$1" out="$2"
  if [[ "$have_sips" -eq 1 ]]; then
    sips -s format jpeg -s formatOptions best "$in" --out "$out" >/dev/null
    return $?
  fi
  if command -v magick >/dev/null 2>&1; then
    magick "$in" -quality 100 "$out"
    return $?
  fi
  convert "$in" -quality 100 "$out"
}

# find: nur Dateien, case-insensitive Ext
while IFS= read -r -d '' f; do
  base="$(basename "$f")"
  stem="${base%.*}"
  out="$DST/${stem}.jpg"

  if [[ -f "$out" ]]; then
    echo "— skip (existiert): $(basename "$out")"
    skip=$((skip + 1))
    continue
  fi

  if to_jpeg "$f" "$out"; then
    echo "OK  $base → $(basename "$out")"
    ok=$((ok + 1))
  else
    echo "!!  fehlgeschlagen: $base" >&2
    fail=$((fail + 1))
    rm -f "$out"
  fi
done < <(find "$SRC" -maxdepth 1 -type f \( \
  -iname '*.heic' -o -iname '*.heif' -o -iname '*.jpg' -o -iname '*.jpeg' \
\) -print0 | sort -z)

echo
echo "==> fertig: $ok neu, $skip übersprungen, $fail Fehler"
echo "    Ziel: $DST"
echo -n "    Dateien: "
ls "$DST" 2>/dev/null | wc -l | tr -d ' '
