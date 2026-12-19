#!/usr/bin/env bash
# Prüft, ob Studio echte CatalogData nutzt (nicht Demo-Fixtures).
# Aufruf aus werkarchiv-Root ODER beliebig:
#   bash catalog/scripts/studio_doctor_mac.sh
set -euo pipefail

DATA="${CATALOG_DATA_ROOT:-$HOME/CatalogData/werkarchiv}"
# expand ~
DATA="${DATA/#\~/$HOME}"
PORT="${STUDIO_PORT:-8787}"
URL="http://127.0.0.1:${PORT}"

echo "==> Studio Doctor"
echo "    CATALOG_DATA_ROOT=$DATA"
echo

ok=0
warn=0

if [[ -d "$DATA" ]]; then
  echo "OK  Ordner existiert: $DATA"
  ok=$((ok + 1))
else
  echo "FEHL  Ordner fehlt: $DATA"
  echo "      Erwartet nach Pipeline/Install: ~/CatalogData/werkarchiv"
  warn=$((warn + 1))
fi

CATALOG="$DATA/catalog.json"
if [[ -f "$CATALOG" ]]; then
  echo "OK  catalog.json: $CATALOG"
  if command -v python3 >/dev/null 2>&1; then
    python3 - <<PY
import json
from pathlib import Path
p = Path("$CATALOG")
d = json.loads(p.read_text())
works = d.get("work_count") or len(d.get("works") or [])
assets = d.get("asset_count") or len(d.get("assets") or [])
print(f"OK  Motive: {works}   Assets: {assets}")
if works < 2:
    print("WARN Wenige Motive — oft noch Demo oder falscher Data-Root")
PY
  fi
  ok=$((ok + 1))
else
  echo "FEHL catalog.json fehlt: $CATALOG"
  echo "      Suche Alternativen…"
  for cand in \
    "$HOME/CatalogData/werkarchiv/catalog.json" \
    "$HOME/CatalogData/catalog.json" \
    "$HOME/Library/Mobile Documents/com~apple~CloudDocs/CatalogData/werkarchiv/catalog.json"
  do
    if [[ -f "$cand" ]]; then
      echo "      gefunden: $cand"
      echo "      → export CATALOG_DATA_ROOT=\"$(dirname "$cand")\""
    fi
  done
  warn=$((warn + 1))
fi

READY="$DATA/work/ready"
if [[ -d "$READY" ]]; then
  n=$(find "$READY" -type f 2>/dev/null | wc -l | tr -d ' ')
  echo "OK  work/ready Dateien: $n"
  ok=$((ok + 1))
else
  echo "FEHL work/ready fehlt: $READY"
  warn=$((warn + 1))
fi

INFO_TMP="$(mktemp)"
echo
echo "==> Laufender Server ($URL/api/info)"
if curl -fsS --max-time 2 "$URL/api/info" >"$INFO_TMP" 2>/dev/null; then
  if command -v python3 >/dev/null 2>&1; then
    python3 - "$INFO_TMP" <<'PY'
import json, sys
from pathlib import Path
info = json.loads(Path(sys.argv[1]).read_text())
demo = bool(info.get("demo"))
root = info.get("data_root") or ""
works = info.get("work_count")
print(f"    data_root: {root}")
print(f"    catalog:   {info.get('catalog_path')}")
print(f"    exists:    {info.get('catalog_exists')}")
print(f"    works:     {works}")
print(f"    demo:      {demo}")
if demo or "fixtures" in root:
    print("FEHL Server läuft im DEMO/Fixtures-Modus")
    print("     → alle Prozesse auf :8787 beenden, dann:")
    print("       export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv")
    print("       npm run studio")
    print("     Browser nur: http://127.0.0.1:8787  (nicht Cursor-Cloud-Preview)")
elif not info.get("catalog_exists"):
    print("FEHL Server-Pfad ohne catalog.json")
elif (works or 0) < 2:
    print("WARN Wenige Motive im laufenden Server")
else:
    print("OK  Server zeigt echte CatalogData")
PY
  else
    cat "$INFO_TMP"
  fi
else
  echo "    kein Server auf $URL — Start:"
  echo "      export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv"
  echo "      npm run studio"
fi
rm -f "$INFO_TMP"

echo
echo "==> Fertig (checks ok≈$ok warn/fehl≈$warn)"
echo "    Erwartet live: demo=false, works ≫ 1, data_root endet auf CatalogData/werkarchiv"
