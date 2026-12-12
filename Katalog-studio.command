#!/bin/bash
# Doppelklick: startet Werkarchiv Studio (holt studio/ bei Bedarf).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

export CATALOG_DATA_ROOT="${CATALOG_DATA_ROOT:-$HOME/CatalogData/werkarchiv}"
export STUDIO_PORT="${STUDIO_PORT:-8787}"
URL="http://127.0.0.1:${STUDIO_PORT}"

if ! command -v node >/dev/null 2>&1; then
  echo "Node.js fehlt. Installieren: https://nodejs.org (LTS) oder brew install node"
  read -r -p "Enter zum Beenden…"
  exit 1
fi

# Browser öffnen, sobald die App antwortet
(
  for _ in $(seq 1 90); do
    if curl -fsS "$URL/api/info" >/dev/null 2>&1; then
      open "$URL/katalog" 2>/dev/null || true
      exit 0
    fi
    sleep 0.5
  done
) &

echo "Werkarchiv Studio → $URL/katalog"
echo "  Projekt: $ROOT"
npm run studio
