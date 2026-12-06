#!/usr/bin/env bash
# Holt die aktuellen Katalog-Skripte vom PR-Branch.
# Aufruf aus dem Repo-Root (werkarchiv/ oder art/):
#   bash catalog/scripts/sync_scripts_mac.sh
# oder:
#   curl -fsSL …/sync_scripts_mac.sh | bash
set -euo pipefail

BRANCH="${CATALOG_BRANCH:-cursor/catalog-pipeline-board-de5c}"
# Commit-SHA pinnt den Stand und umgeht raw.githubusercontent.com-Caches
REF="${CATALOG_SCRIPTS_REF:-cursor/catalog-pipeline-board-de5c}"
BASE="https://raw.githubusercontent.com/huemmecke/art/${REF}/catalog/scripts"

# Ziel: CATALOG_SCRIPTS_DIR oder $PWD/catalog/scripts (nie dirname $0 — curl|bash)
if [[ -n "${CATALOG_SCRIPTS_DIR:-}" ]]; then
  SCRIPTS="$CATALOG_SCRIPTS_DIR"
elif [[ -d "$PWD/catalog" || -d "$PWD/catalog/scripts" ]]; then
  SCRIPTS="$PWD/catalog/scripts"
elif [[ -d "$PWD/scripts" && -f "$PWD/PROJECT.md" ]]; then
  SCRIPTS="$PWD/scripts"
else
  echo "Fehler: bitte im werkarchiv-/art-Root ausführen (erwarte catalog/)." >&2
  echo "Aktuell: $PWD" >&2
  echo "Oder: CATALOG_SCRIPTS_DIR=/pfad/zu/catalog/scripts bash …" >&2
  exit 1
fi

mkdir -p "$SCRIPTS"
echo "Ziel: $SCRIPTS  (ref=$REF)"
for f in paths.py wv.py media_meta.py visual_group.py ingest.py assign_ids.py build_work_sidecars.py vision_enrich.py assign_work_ids.py apply_vision_ids.py qr_scan.py board.py reset_and_rerun.sh sync_scripts_mac.sh; do
  echo "→ $f"
  curl -fsSL -H 'Cache-Control: no-cache' "$BASE/$f?$(date +%s)" -o "$SCRIPTS/$f"
done
chmod +x "$SCRIPTS"/*.py "$SCRIPTS/sync_scripts_mac.sh" 2>/dev/null || true
echo "OK: Skripte in $SCRIPTS"
echo "Danach:"
echo "  source catalog/config/local-paths.env 2>/dev/null || true"
echo "  source catalog/.venv/bin/activate 2>/dev/null || true"
echo "  python catalog/scripts/build_work_sidecars.py"
echo "  python catalog/scripts/vision_enrich.py"
