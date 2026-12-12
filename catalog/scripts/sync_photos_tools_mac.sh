#!/usr/bin/env bash
# Holt Foto-Export- + JPG-Konvert-Skripte/Docs in den lokalen werkarchiv-Ordner.
# Aufruf aus dem Project-Root:
#   bash catalog/scripts/sync_photos_tools_mac.sh
set -euo pipefail

REPO_URL="${CATALOG_REPO_URL:-https://github.com/huemmecke/art.git}"
BRANCH="${CATALOG_BRANCH:-cursor/catalog-pipeline-board-de5c}"

if [[ -d "$PWD/catalog" ]]; then
  ROOT="$PWD"
else
  echo "Bitte im werkarchiv-Root ausführen (erwarte catalog/)." >&2
  exit 1
fi

tmp="$(mktemp -d)"
cleanup() { rm -rf "$tmp"; }
trap cleanup EXIT

echo "==> Hole $BRANCH …"
git clone --branch "$BRANCH" --single-branch --depth 1 "$REPO_URL" "$tmp/art"

mkdir -p "$ROOT/catalog/scripts" "$ROOT/catalog/docs"
for f in \
  export_album_photos.sh \
  export_art_studio_photos.sh \
  export_art_hooks_photos.sh \
  heic_jpg_to_jpg.sh \
  sort_new_export_vs_original.sh \
  sync_photos_tools_mac.sh \
  sync_studio_mac.sh
do
  cp -f "$tmp/art/catalog/scripts/$f" "$ROOT/catalog/scripts/$f"
done

cp -f "$tmp/art/catalog/Katalog-fotos-export.command" "$ROOT/catalog/" 2>/dev/null || true
cp -f "$tmp/art/catalog/Katalog-fotos-export-hooks.command" "$ROOT/catalog/" 2>/dev/null || true
cp -f "$tmp/art/catalog/Katalog-heic-jpg-to-jpg.command" "$ROOT/catalog/" 2>/dev/null || true
cp -f "$tmp/art/catalog/docs/apple-photos-export.md" "$ROOT/catalog/docs/"
cp -f "$tmp/art/catalog/docs/mac-quickstart.md" "$ROOT/catalog/docs/" 2>/dev/null || true
cp -f "$tmp/art/README.md" "$ROOT/README.md" 2>/dev/null || true

chmod +x "$ROOT/catalog/scripts/"*.sh \
  "$ROOT/catalog/Katalog-fotos-export.command" \
  "$ROOT/catalog/Katalog-fotos-export-hooks.command" \
  "$ROOT/catalog/Katalog-heic-jpg-to-jpg.command" 2>/dev/null || true

echo
echo "OK — Skripte unter catalog/scripts/"
echo "  bash catalog/scripts/export_art_hooks_photos.sh"
echo "  bash catalog/scripts/heic_jpg_to_jpg.sh /Users/martinhuemmecke/Desktop/art/art_hooks"
