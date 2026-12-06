#!/usr/bin/env bash
# Löscht Pipeline-Ausgaben unter $CATALOG_DATA_ROOT und lässt Ingest + Katalog neu laufen.
set -euo pipefail

CATALOG_DIR="$(cd "$(dirname "$0")/.." && pwd)"   # …/werkarchiv/catalog
PROJECT="$(cd "$CATALOG_DIR/.." && pwd)"         # …/werkarchiv

# shellcheck disable=SC1091
[[ -f "$CATALOG_DIR/config/local-paths.env" ]] && source "$CATALOG_DIR/config/local-paths.env"
# shellcheck disable=SC1091
[[ -f "$CATALOG_DIR/.venv/bin/activate" ]] && source "$CATALOG_DIR/.venv/bin/activate"

DATA="${CATALOG_DATA_ROOT:-$HOME/CatalogData/werkarchiv}"
mkdir -p "$DATA"
DATA="$(cd "$DATA" && pwd)"

echo "==> Project: $PROJECT"
echo "==> Data:    $DATA"

INBOX="$DATA/inbox"
WORK="$DATA/work"
mkdir -p "$INBOX" "$WORK"

inbox_count=$(find "$INBOX" -type f \( \
  -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.heic' -o \
  -iname '*.heif' -o -iname '*.tif' -o -iname '*.tiff' -o -iname '*.mp4' -o \
  -iname '*.mov' -o -iname '*.m4v' \
\) 2>/dev/null | wc -l | tr -d ' ')
echo "    inbox media: $inbox_count"

for d in sidecars manifests reports derivatives masters quarantine; do
  if [[ -e "$DATA/$d" ]]; then
    echo "    rm -rf $d/"
    rm -rf "$DATA/$d"
  fi
done
if [[ -f "$DATA/catalog.json" ]]; then
  echo "    rm catalog.json"
  rm -f "$DATA/catalog.json"
fi

if [[ "$inbox_count" -gt 0 ]]; then
  echo "    reset work/"
  rm -rf "$WORK"
  mkdir -p "$WORK"
else
  echo "!! inbox leer — work/ bleibt, Katalog wird aus work neu gebaut"
fi

mkdir -p "$DATA"/{inbox,work,sidecars,manifests,reports,derivatives,masters,quarantine}

cd "$PROJECT"

# Alter Script-Stand erzeugt noch ready/{id}/ Unterordner + lässt .mov in work/
if ! grep -q "flatten_ready_subdirs" "$CATALOG_DIR/scripts/build_work_sidecars.py"; then
  echo "FEHLER: build_work_sidecars.py ist veraltet (kein flat ready/)." >&2
  echo "Scripts liegen hier: $CATALOG_DIR/scripts" >&2
  echo "Bitte syncen (fester Commit), dann Reset erneut:" >&2
  echo "  cd \"$PROJECT\"" >&2
  echo "  export CATALOG_SCRIPTS_REF=7c8f01dff1e31d2bd8f929c901b002101144bbd1" >&2
  echo "  bash catalog/scripts/sync_scripts_mac.sh" >&2
  exit 1
fi
echo "    script-layout: flat ready/ OK ($CATALOG_DIR/scripts/build_work_sidecars.py)"

if [[ "$inbox_count" -gt 0 ]]; then
  echo "==> ingest.py"
  python catalog/scripts/ingest.py
fi

echo "==> build_work_sidecars.py"
python catalog/scripts/build_work_sidecars.py
# Erwartung: erste Zeile enthält PIPELINE_LAYOUT=flat-ready-v1

# Guard: keine Medien lose in work/ (müssen unter work/ready/ liegen)
loose=$(find "$WORK" -maxdepth 1 -type f \( \
  -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.heic' -o \
  -iname '*.heif' -o -iname '*.tif' -o -iname '*.tiff' -o -iname '*.mp4' -o \
  -iname '*.mov' -o -iname '*.m4v' \
\) 2>/dev/null | wc -l | tr -d ' ')
if [[ "$loose" -gt 0 ]]; then
  echo "!! $loose Datei(en) noch lose in work/ — erneuter Sweep:"
  python catalog/scripts/build_work_sidecars.py
  loose=$(find "$WORK" -maxdepth 1 -type f \( \
    -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.heic' -o \
    -iname '*.heif' -o -iname '*.tif' -o -iname '*.tiff' -o -iname '*.mp4' -o \
    -iname '*.mov' -o -iname '*.m4v' \
  \) 2>/dev/null | wc -l | tr -d ' ')
  if [[ "$loose" -gt 0 ]]; then
    echo "!! FEHLER: immer noch $loose lose Datei(en) in $WORK" >&2
    find "$WORK" -maxdepth 1 -type f \( -iname '*.mov' -o -iname '*.mp4' -o -iname '*.m4v' \) -print >&2 || true
    exit 1
  fi
fi
echo "    work/-Root ohne lose Medien OK"

echo "==> vision_enrich.py (lokales Qwen2.5-VL, Default 3B)"
# 7B OOM auf vielen 32‑GB-Minis — 3B erzwingen, außer explizit gesetzt
export CATALOG_VLM_REPO="${CATALOG_VLM_REPO:-mlx-community/Qwen2.5-VL-3B-Instruct-4bit}"
python catalog/scripts/vision_enrich.py || {
  echo "  !! Vision fehlgeschlagen/übersprungen — catalog.json ohne Beschreibungen"
}

echo "==> assign_work_ids.py (IMG_* → MH-{JAHR}-{UID}, Meta in catalog.json)"
python catalog/scripts/assign_work_ids.py || {
  echo "  !! ID-Assign übersprungen"
}

echo "==> frontal_extract.py (Frontalansicht + presentation.*)"
python catalog/scripts/frontal_extract.py || {
  echo "  !! Frontal-Extrakt übersprungen"
}

loose=$(find "$WORK" -maxdepth 1 -type f \( -iname '*.mov' -o -iname '*.mp4' -o -iname '*.m4v' \) 2>/dev/null | wc -l | tr -d ' ')
if [[ "$loose" -gt 0 ]]; then
  echo "!! FEHLER: $loose Video(s) noch in work/-Root nach assign" >&2
  find "$WORK" -maxdepth 1 -type f \( -iname '*.mov' -o -iname '*.mp4' -o -iname '*.m4v' \) -print >&2
  exit 1
fi

echo "==> Fertig"
echo "    Review-UI: python catalog/scripts/review_ui.py"
ls -la "$DATA/catalog.json"
python -c "import json; d=json.load(open('$DATA/catalog.json')); print(f\"    {d['work_count']} Werke, {d['asset_count']} Assets\"); n=sum(1 for w in d.get('works',[]) if (w.get('catalog') or {}).get('description')); print(f\"    davon mit Beschreibung: {n}\"); import os; r=os.path.join('$DATA','work','ready'); print(f\"    ready-Ordner: {len([x for x in os.listdir(r) if not x.startswith('.')]) if os.path.isdir(r) else 0}\")"
