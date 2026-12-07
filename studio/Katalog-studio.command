#!/bin/bash
# Doppelklick auf dem Mac: startet Werkarchiv Studio (Next.js).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
export CATALOG_DATA_ROOT="${CATALOG_DATA_ROOT:-$HOME/CatalogData/werkarchiv}"
PORT="${STUDIO_PORT:-8787}"

if [[ ! -d node_modules ]]; then
  echo "==> npm install (einmalig)"
  npm install
fi

echo "Werkarchiv Studio (Next.js) → http://127.0.0.1:${PORT}"
echo "  CATALOG_DATA_ROOT=$CATALOG_DATA_ROOT"
npm run dev -- -p "$PORT" -H 127.0.0.1
