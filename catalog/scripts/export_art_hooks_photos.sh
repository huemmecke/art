#!/usr/bin/env bash
# Wrapper: Album Art_hooks → Desktop/art/art_hooks
# Docs: catalog/docs/apple-photos-export.md
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
EXPORT_DIR="${ART_HOOKS_EXPORT_DIR:-/Users/martinhuemmecke/Desktop/art/art_hooks}"
ALBUM="${ART_HOOKS_ALBUM:-Art_hooks}"
MODE="${1:-update}"
exec bash "$ROOT/export_album_photos.sh" "$ALBUM" "$EXPORT_DIR" "$MODE"
