#!/bin/bash
# Doppelklick auf dem Mac: startet Werkarchiv Studio auf localhost:8787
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

if [[ ! -d node_modules/next ]]; then
  echo "==> npm install (einmalig)"
  npm install
fi

if [[ ! -f "$CATALOG_DATA_ROOT/catalog.json" ]]; then
  echo "WARN: catalog.json fehlt unter $CATALOG_DATA_ROOT"
fi

# Browser öffnen, sobald der Port antwortet — Demo-Fixtures nicht als Erfolg öffnen
(
  for _ in $(seq 1 60); do
    if body="$(curl -fsS "$URL/api/info" 2>/dev/null)"; then
      if echo "$body" | grep -E -q '"demo"[[:space:]]*:[[:space:]]*true|fixtures'; then
        sleep 0.5
        continue
      fi
      open "$URL/katalog" 2>/dev/null || true
      exit 0
    fi
    sleep 0.5
  done
) &

echo "Werkarchiv Studio → $URL"
echo "  CATALOG_DATA_ROOT=$CATALOG_DATA_ROOT"
npm run studio
