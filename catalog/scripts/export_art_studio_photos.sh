#!/usr/bin/env bash
# Exportiert Album "Art_Studio" aus Apple Fotos nach Desktop/art/art-studio.
# Docs: catalog/docs/apple-photos-export.md
set -euo pipefail

EXPORT_DIR="${ART_STUDIO_EXPORT_DIR:-/Users/martinhuemmecke/Desktop/art/art-studio}"
ALBUM="${ART_STUDIO_ALBUM:-Art_Studio}"
MODE="${1:-update}"

export PATH="${HOME}/.local/bin:${PATH}"

if ! command -v osxphotos >/dev/null 2>&1; then
  echo "osxphotos fehlt."
  echo "Install:"
  echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"
  echo "  source \"\$HOME/.local/bin/env\""
  echo "  uv tool install --python 3.13 osxphotos"
  exit 1
fi

mkdir -p "$EXPORT_DIR"
echo "==> Album:  $ALBUM"
echo "==> Ziel:   $EXPORT_DIR"
echo "==> Mode:   $MODE   (update | full | uuid)"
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
    echo "Usage: $0 [update|full|uuid]" >&2
    exit 2
    ;;
esac

echo
echo "==> Dateien im Ziel:"
ls "$EXPORT_DIR" | wc -l
echo "Weiter: cp -n \"$EXPORT_DIR\"/* ~/CatalogData/werkarchiv/inbox/"
echo "Docs: catalog/docs/apple-photos-export.md"
