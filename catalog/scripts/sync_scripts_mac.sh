#!/usr/bin/env bash
# Holt die aktuellen Katalog-Skripte vom PR-Branch.
# Aufruf aus dem Repo-Root (werkarchiv/ oder art/):
#   bash catalog/scripts/sync_scripts_mac.sh
# oder:
#   curl -fsSL …/sync_scripts_mac.sh | bash
set -euo pipefail

BRANCH="${CATALOG_BRANCH:-cursor/catalog-pipeline-board-de5c}"
BASE="https://raw.githubusercontent.com/huemmecke/art/${BRANCH}/catalog/scripts"

# Zielverzeichnis: immer relativ zum aktuellen Arbeitsverzeichnis,
# nicht zu $0 (bei curl|bash ist $0 unzuverlässig).
if [[ -d "$PWD/catalog/scripts" ]]; then
  SCRIPTS="$PWD/catalog/scripts"
elif [[ -d "$PWD/scripts" && -f "$PWD/PROJECT.md" ]]; then
  SCRIPTS="$PWD/scripts"
elif [[ -d "$PWD/../catalog/scripts" ]]; then
  SCRIPTS="$(cd "$PWD/../catalog/scripts" && pwd)"
else
  echo "Fehler: bitte im werkarchiv-/art-Root ausführen (erwarte catalog/scripts/)." >&2
  echo "Aktuell: $PWD" >&2
  exit 1
fi

mkdir -p "$SCRIPTS"
echo "Ziel: $SCRIPTS"
for f in paths.py wv.py ingest.py assign_ids.py build_work_sidecars.py qr_scan.py board.py sync_scripts_mac.sh; do
  echo "→ $f"
  curl -fsSL "$BASE/$f" -o "$SCRIPTS/$f"
done
chmod +x "$SCRIPTS"/*.py "$SCRIPTS/sync_scripts_mac.sh" 2>/dev/null || true
echo "OK: Skripte in $SCRIPTS"
echo "Danach:"
echo "  source catalog/config/local-paths.env 2>/dev/null || true"
echo "  source catalog/.venv/bin/activate 2>/dev/null || true"
echo "  python catalog/scripts/build_work_sidecars.py"
