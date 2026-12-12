#!/bin/bash
# Doppelklick in Finder → Terminal öffnet sich und startet Ingest + Katalog.
set -euo pipefail

cd "$(dirname "$0")"
CATALOG_DIR="$(pwd)"
PROJECT="$(cd .. && pwd)"

clear
echo "════════════════════════════════════════"
echo "  Werkarchiv — Katalog starten"
echo "════════════════════════════════════════"
echo "Projekt: $PROJECT"
echo

# shellcheck disable=SC1091
if [[ -f "$CATALOG_DIR/config/local-paths.env" ]]; then
  source "$CATALOG_DIR/config/local-paths.env"
else
  echo "Hinweis: local-paths.env fehlt — nutze Defaults."
  export CATALOG_DATA_ROOT="${CATALOG_DATA_ROOT:-$HOME/CatalogData/werkarchiv}"
fi

# shellcheck disable=SC1091
if [[ -f "$CATALOG_DIR/.venv/bin/activate" ]]; then
  source "$CATALOG_DIR/.venv/bin/activate"
else
  echo "FEHLER: catalog/.venv nicht gefunden."
  echo "Zuerst bootstrap/install ausführen."
  echo
  read -r -p "Fenster schließen mit Enter…"
  exit 1
fi

echo "Daten:   $CATALOG_DATA_ROOT"
echo
mkdir -p "$CATALOG_DATA_ROOT"/{inbox,work}

cd "$PROJECT"
echo "→ ingest.py"
python catalog/scripts/ingest.py
echo
echo "→ build_work_sidecars.py"
python catalog/scripts/build_work_sidecars.py
echo
echo "→ vision_enrich.py (lokales Qwen2.5-VL, Default 3B)"
export CATALOG_VLM_REPO="${CATALOG_VLM_REPO:-mlx-community/Qwen2.5-VL-3B-Instruct-4bit}"
python catalog/scripts/vision_enrich.py || echo "  !! Vision übersprungen/fehlgeschlagen"
echo
echo "→ assign_work_ids.py (MH-{JAHR}-{UID}, flat ready/, inkl. MOV)"
python catalog/scripts/assign_work_ids.py || echo "  !! ID-Assign übersprungen"
echo
echo "→ frontal_extract.py"
python catalog/scripts/frontal_extract.py || echo "  !! Frontal übersprungen"
echo
echo "════════════════════════════════════════"
echo "  Fertig"
echo "  Review: python catalog/scripts/review_ui.py"
if [[ -f "$CATALOG_DATA_ROOT/catalog.json" ]]; then
  python -c "import json; d=json.load(open('$CATALOG_DATA_ROOT/catalog.json')); print(f\"  {d.get('work_count')} Werke, {d.get('asset_count')} Assets\"); n=sum(1 for w in d.get('works',[]) if (w.get('catalog') or {}).get('description')); print(f\"  mit Beschreibung: {n}\")"
  echo "  $CATALOG_DATA_ROOT/catalog.json"
fi
echo "════════════════════════════════════════"
echo
read -r -p "Fenster schließen mit Enter…"
