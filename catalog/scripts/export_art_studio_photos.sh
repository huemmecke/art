#!/usr/bin/env bash
# Wrapper: Album Art_Studio → Desktop/art/art-studio
# Docs: catalog/docs/apple-photos-export.md
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
EXPORT_DIR="${ART_STUDIO_EXPORT_DIR:-/Users/martinhuemmecke/Desktop/art/art-studio}"
ALBUM="${ART_STUDIO_ALBUM:-Art_Studio}"
MODE="${1:-update}"
exec bash "$ROOT/export_album_photos.sh" "$ALBUM" "$EXPORT_DIR" "$MODE"
