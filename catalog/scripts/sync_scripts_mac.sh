#!/usr/bin/env bash
# Holt die aktuellen Katalog-Skripte vom PR-Branch.
# Aufruf aus dem Repo-Root (werkarchiv/ oder art/):
#   bash catalog/scripts/sync_scripts_mac.sh
set -euo pipefail

BRANCH="${CATALOG_BRANCH:-cursor/preserve-auto-ids-de5c}"
# Default: fester Commit — Branch-Namen cachen bei raw.githubusercontent oft alt
# Nach Push dieses Branches: CATALOG_SCRIPTS_REF=<sha> setzen oder unten aktualisieren
REF="${CATALOG_SCRIPTS_REF:-8d349a476c9cfb2ff9451d918d56192cf0b2a0e8}"
BASE="https://raw.githubusercontent.com/huemmecke/art/${REF}/catalog/scripts"
CFG_BASE="https://raw.githubusercontent.com/huemmecke/art/${REF}/catalog/config"

if [[ -n "${CATALOG_SCRIPTS_DIR:-}" ]]; then
  SCRIPTS="$CATALOG_SCRIPTS_DIR"
elif [[ -d "$PWD/catalog" || -d "$PWD/catalog/scripts" ]]; then
  SCRIPTS="$PWD/catalog/scripts"
elif [[ -d "$PWD/scripts" && -f "$PWD/PROJECT.md" ]]; then
  SCRIPTS="$PWD/scripts"
else
  echo "Fehler: bitte im werkarchiv-/art-Root ausführen (erwarte catalog/)." >&2
  echo "Aktuell: $PWD" >&2
  exit 1
fi

ROOT="$(cd "$SCRIPTS/.." && pwd)"
mkdir -p "$SCRIPTS" "$ROOT/config"
echo "Ziel: $SCRIPTS"
echo "Ref:  $REF"
for f in paths.py wv.py media_meta.py visual_group.py video_link.py ingest.py assign_ids.py build_work_sidecars.py vision_enrich.py assign_work_ids.py apply_vision_ids.py recover_temp_auto_ids.py frontal_extract.py review_ui.py qr_scan.py board.py reset_and_rerun.sh sync_scripts_mac.sh; do
  echo "→ $f"
  curl -fsSL -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' \
    "$BASE/$f?$(date +%s)" -o "$SCRIPTS/$f"
done
echo "→ pipeline.yaml"
curl -fsSL -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' \
  "$CFG_BASE/pipeline.yaml?$(date +%s)" -o "$ROOT/config/pipeline.yaml"
chmod +x "$SCRIPTS"/*.py "$SCRIPTS"/*.sh 2>/dev/null || true

if ! grep -q "flatten_ready_subdirs" "$SCRIPTS/build_work_sidecars.py"; then
  echo "FEHLER: Sync hat keinen flat-ready Stand geladen (ref=$REF)" >&2
  exit 1
fi
if ! grep -q "link_videos_to_clusters" "$SCRIPTS/build_work_sidecars.py"; then
  echo "FEHLER: video-link fehlt in build_work_sidecars.py (ref=$REF)" >&2
  exit 1
fi
if [[ ! -f "$SCRIPTS/video_link.py" ]]; then
  echo "FEHLER: video_link.py fehlt" >&2
  exit 1
fi

if ! grep -q "AUTO_ID_RE" "$SCRIPTS/wv.py"; then
  echo "FEHLER: wv.py erkennt Auto-IDs nicht (ref=$REF)" >&2
  exit 1
fi
if [[ ! -f "$SCRIPTS/recover_temp_auto_ids.py" ]]; then
  echo "FEHLER: recover_temp_auto_ids.py fehlt" >&2
  exit 1
fi

echo "OK: flat ready/ + video-link + Auto-ID-Preserve + recover geladen"
echo
echo "TEMP→Auto-ID Restore (kein Pipeline-Rerun):"
echo "  source catalog/config/local-paths.env && source catalog/.venv/bin/activate"
echo "  python catalog/scripts/recover_temp_auto_ids.py --dry-run"
echo "  python catalog/scripts/recover_temp_auto_ids.py"
