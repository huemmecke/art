#!/usr/bin/env bash
# Holt die aktuellen Katalog-Skripte vom PR-Branch.
# Aufruf aus dem Repo-Root (werkarchiv/ oder art/):
#   bash catalog/scripts/sync_scripts_mac.sh
set -uo pipefail

BRANCH="${CATALOG_BRANCH:-cursor/studio-group-ui-de5c}"
# Default: Branch Tip (oder CATALOG_SCRIPTS_REF=Commit-SHA)
REF="${CATALOG_SCRIPTS_REF:-cursor/studio-group-ui-de5c}"
BASE="https://raw.githubusercontent.com/huemmecke/art/${REF}/catalog/scripts"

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

mkdir -p "$SCRIPTS"
echo "Ziel: $SCRIPTS"
echo "Ref:  $REF"
for f in paths.py wv.py media_meta.py visual_group.py video_link.py ingest.py assign_ids.py build_work_sidecars.py vision_enrich.py assign_work_ids.py apply_vision_ids.py recover_temp_auto_ids.py repair_catalog_media_paths.py frontal_extract.py review_ui.py qr_scan.py board.py regroup_inbox.py prepare_video_stills.py rerender_video_stills.py export_image_webp.py match_video_stills.py build_web_previews.py fix_regroup_years.py drop_regroup_year.py reset_and_rerun.sh sync_scripts_mac.sh; do
  echo "→ $f"
  curl -fsSL -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' \
    "$BASE/$f?$(date +%s)" -o "$SCRIPTS/$f" || echo "  (skip $f)"
done
chmod +x "$SCRIPTS"/*.py "$SCRIPTS"/*.sh 2>/dev/null || true

if ! grep -q "PIPELINE_LAYOUT=flat-ready-v1" "$SCRIPTS/build_work_sidecars.py" \
  && ! grep -q "flatten_ready_subdirs" "$SCRIPTS/build_work_sidecars.py"; then
  echo "FEHLER: Sync hat keinen flat-ready Stand geladen (ref=$REF)" >&2
  exit 1
fi

# Nach diesem Commit kommt der Banner; bis dahin reicht flatten_ready_subdirs
if grep -q "flatten_ready_subdirs" "$SCRIPTS/build_work_sidecars.py"; then
  echo "OK: flat ready/ Script geladen"
else
  echo "FEHLER: flatten_ready_subdirs fehlt" >&2
  exit 1
fi

echo
echo "Prüfen:"
echo "  grep PIPELINE_LAYOUT catalog/scripts/build_work_sidecars.py || grep flatten_ready catalog/scripts/build_work_sidecars.py | head"
echo "Dann Gruppierung:"
echo "  source catalog/.venv/bin/activate"
echo "  export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv"
echo "  python catalog/scripts/regroup_inbox.py --images-only"
echo "  python catalog/scripts/prepare_video_stills.py"
echo "  python catalog/scripts/export_image_webp.py"
echo "  python catalog/scripts/match_video_stills.py"
echo "Fortschritt Bilder: ~/CatalogData/werkarchiv/reports/group-progress.md"
echo "Fortschritt Videos: ~/CatalogData/werkarchiv/reports/video-stills-progress.md"
echo "Fortschritt WebP:   ~/CatalogData/werkarchiv/reports/image-webp-progress.md"
echo "Fortschritt Match:  ~/CatalogData/werkarchiv/reports/video-match-progress.md"
