#!/usr/bin/env bash
# Generischer Apple-Fotos-Album-Export via osxphotos.
# Docs: catalog/docs/apple-photos-export.md
#
# Usage:
#   bash catalog/scripts/export_album_photos.sh Art_hooks /Users/martinhuemmecke/Desktop/art/art_hooks
#   bash catalog/scripts/export_album_photos.sh Art_hooks /Users/.../art_hooks update
#   bash catalog/scripts/export_album_photos.sh Art_Studio /Users/.../art-studio full
set -euo pipefail

ALBUM="${1:-}"
EXPORT_DIR="${2:-}"
MODE="${3:-update}"

if [[ -z "$ALBUM" || -z "$EXPORT_DIR" ]]; then
  echo "Usage: $0 <AlbumName> <ExportDir> [update|full|uuid]" >&2
  echo "Beispiel: $0 Art_hooks /Users/martinhuemmecke/Desktop/art/art_hooks" >&2
  exit 2
fi

export PATH="${HOME}/.local/bin:${PATH}"

if ! command -v osxphotos >/dev/null 2>&1; then
  echo "osxphotos fehlt."
  echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"
  echo "  source \"\$HOME/.local/bin/env\""
  echo "  uv tool install --python 3.13 osxphotos"
  exit 1
fi

mkdir -p "$EXPORT_DIR"
echo "==> Album:  $ALBUM"
echo "==> Ziel:   $EXPORT_DIR"
echo "==> Mode:   $MODE"
echo

case "$MODE" in
  update)
    osxphotos export "$EXPORT_DIR" \
      --album "$ALBUM" \
      --skip-edited \
      --download-missing \
      --update \
      --verbose
    ;;
  full)
    osxphotos export "$EXPORT_DIR" \
      --album "$ALBUM" \
      --skip-edited \
      --download-missing \
      --verbose
    ;;
  uuid)
    osxphotos export "$EXPORT_DIR" \
      --album "$ALBUM" \
      --skip-edited \
      --download-missing \
      --filename "{original_name}_{uuid}" \
      --verbose
    ;;
  *)
    echo "Mode muss update|full|uuid sein." >&2
    exit 2
    ;;
esac

echo
echo "==> Dateien im Ziel:"
ls "$EXPORT_DIR" | wc -l
echo "Weiter optional: cp -n \"$EXPORT_DIR\"/* ~/CatalogData/werkarchiv/inbox/"
