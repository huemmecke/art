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
PIPELINE_RUNS="$DATA/reports/pipeline_runs"
mkdir -p "$INBOX" "$WORK" "$PIPELINE_RUNS"

# --- Laufstatistik (für Bewertung / T010) ---
RUN_STAMP="$(date -u +%Y%m%d_%H%M%S)"
RUN_STARTED_EPOCH="$(date +%s)"
RUN_STARTED_ISO="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
STAGE_NAMES=()
STAGE_STARTED=()
STAGE_SECONDS=()
STAGE_STATUS=()

stage_begin() {
  STAGE_NAMES+=("$1")
  STAGE_STARTED+=("$(date +%s)")
  echo "==> $1"
}

stage_end() {
  local status="${1:-ok}"
  local idx=$((${#STAGE_NAMES[@]} - 1))
  local started="${STAGE_STARTED[$idx]}"
  local now
  now="$(date +%s)"
  STAGE_SECONDS+=("$((now - started))")
  STAGE_STATUS+=("$status")
  echo "    stage ${STAGE_NAMES[$idx]}: ${STAGE_SECONDS[$idx]}s ($status)"
}

write_pipeline_report() {
  local finished_epoch finished_iso total_sec report_path
  finished_epoch="$(date +%s)"
  finished_iso="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  total_sec=$((finished_epoch - RUN_STARTED_EPOCH))
  report_path="$PIPELINE_RUNS/pipeline_${RUN_STAMP}.json"
  mkdir -p "$PIPELINE_RUNS"

  # JSON via Python (zuverlässig auf macOS Bash 3.2)
  STAGE_NAMES_JSON="$(printf '%s\n' "${STAGE_NAMES[@]:-}")"
  STAGE_SECONDS_JSON="$(printf '%s\n' "${STAGE_SECONDS[@]:-}")"
  STAGE_STATUS_JSON="$(printf '%s\n' "${STAGE_STATUS[@]:-}")"
  export STAGE_NAMES_JSON STAGE_SECONDS_JSON STAGE_STATUS_JSON
  export RUN_STAMP RUN_STARTED_ISO finished_iso total_sec report_path DATA inbox_count
  python - <<'PY'
import json, os
from pathlib import Path

names = [n for n in os.environ.get("STAGE_NAMES_JSON", "").splitlines() if n]
secs = [int(x) for x in os.environ.get("STAGE_SECONDS_JSON", "").splitlines() if x != ""]
stats = [s for s in os.environ.get("STAGE_STATUS_JSON", "").splitlines() if s]
stages = []
for i, name in enumerate(names):
    stages.append({
        "name": name,
        "seconds": secs[i] if i < len(secs) else None,
        "status": stats[i] if i < len(stats) else "unknown",
    })

catalog = Path(os.environ["DATA"]) / "catalog.json"
summary = {}
if catalog.is_file():
    try:
        d = json.loads(catalog.read_text(encoding="utf-8"))
        works = d.get("works") or []
        n_desc = sum(1 for w in works if (w.get("catalog") or {}).get("description"))
        summary = {
            "work_count": d.get("work_count"),
            "asset_count": d.get("asset_count"),
            "with_description": n_desc,
            "run_id": d.get("run_id"),
        }
    except Exception as exc:
        summary = {"error": str(exc)}

ready = Path(os.environ["DATA"]) / "work" / "ready"
ready_count = 0
if ready.is_dir():
    ready_count = sum(1 for p in ready.iterdir() if p.is_file() and not p.name.startswith("."))

report = {
    "kind": "pipeline_run",
    "script": "reset_and_rerun.sh",
    "run_stamp": os.environ["RUN_STAMP"],
    "started_at": os.environ["RUN_STARTED_ISO"],
    "finished_at": os.environ["finished_iso"],
    "duration_sec": int(os.environ["total_sec"]),
    "data_root": os.environ["DATA"],
    "inbox_media": int(os.environ.get("inbox_count") or 0),
    "stages": stages,
    "catalog": summary,
    "ready_files": ready_count,
}
path = Path(os.environ["report_path"])
path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"    timing-report: {path}")
print(f"    duration: {report['duration_sec']}s ({report['duration_sec'] / 3600:.2f}h)")
PY
}

inbox_count=$(find "$INBOX" -type f \( \
  -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.heic' -o \
  -iname '*.heif' -o -iname '*.tif' -o -iname '*.tiff' -o -iname '*.mp4' -o \
  -iname '*.mov' -o -iname '*.m4v' \
\) 2>/dev/null | wc -l | tr -d ' ')
echo "    inbox media: $inbox_count"

# reports/ wipe, aber pipeline_runs/ behalten (Bewertung über Resets hinweg)
if [[ -d "$DATA/reports" ]]; then
  echo "    reset reports/ (behalte pipeline_runs/)"
  find "$DATA/reports" -mindepth 1 -maxdepth 1 ! -name pipeline_runs -exec rm -rf {} +
fi
for d in sidecars manifests derivatives masters quarantine; do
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
mkdir -p "$PIPELINE_RUNS"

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
  stage_begin "ingest.py"
  python catalog/scripts/ingest.py
  stage_end ok
fi

stage_begin "build_work_sidecars.py"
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
    stage_end error
    write_pipeline_report || true
    exit 1
  fi
fi
echo "    work/-Root ohne lose Medien OK"
stage_end ok

stage_begin "vision_enrich.py"
# 7B OOM auf vielen 32‑GB-Minis — 3B erzwingen, außer explizit gesetzt
export CATALOG_VLM_REPO="${CATALOG_VLM_REPO:-mlx-community/Qwen2.5-VL-3B-Instruct-4bit}"
if python catalog/scripts/vision_enrich.py; then
  stage_end ok
else
  echo "  !! Vision fehlgeschlagen/übersprungen — catalog.json ohne Beschreibungen"
  stage_end skipped
fi

stage_begin "assign_work_ids.py"
if python catalog/scripts/assign_work_ids.py; then
  stage_end ok
else
  echo "  !! ID-Assign übersprungen"
  stage_end skipped
fi

stage_begin "frontal_extract.py"
if python catalog/scripts/frontal_extract.py; then
  stage_end ok
else
  echo "  !! Frontal-Extrakt übersprungen"
  stage_end skipped
fi

loose=$(find "$WORK" -maxdepth 1 -type f \( -iname '*.mov' -o -iname '*.mp4' -o -iname '*.m4v' \) 2>/dev/null | wc -l | tr -d ' ')
if [[ "$loose" -gt 0 ]]; then
  echo "!! FEHLER: $loose Video(s) noch in work/-Root nach assign" >&2
  find "$WORK" -maxdepth 1 -type f \( -iname '*.mov' -o -iname '*.mp4' -o -iname '*.m4v' \) -print >&2
  write_pipeline_report || true
  exit 1
fi

echo "==> Fertig"
echo "    Review-UI: python catalog/scripts/review_ui.py"
ls -la "$DATA/catalog.json"
python -c "import json; d=json.load(open('$DATA/catalog.json')); print(f\"    {d['work_count']} Werke, {d['asset_count']} Assets\"); n=sum(1 for w in d.get('works',[]) if (w.get('catalog') or {}).get('description')); print(f\"    davon mit Beschreibung: {n}\"); import os; r=os.path.join('$DATA','work','ready'); print(f\"    ready-Ordner: {len([x for x in os.listdir(r) if not x.startswith('.')]) if os.path.isdir(r) else 0}\")"
write_pipeline_report
