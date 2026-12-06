#!/usr/bin/env bash
# Bootstrap der Katalog-Pipeline auf Apple Silicon Mac Mini.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
CATALOG="$ROOT/catalog"
VENV="$CATALOG/.venv"
REQ="$CATALOG/requirements-mac.txt"
DATA_ROOT="${CATALOG_DATA_ROOT:-$HOME/CatalogData}"
MODEL_ROOT="${CATALOG_MODEL_ROOT:-$HOME/CatalogModels}"
# Bekannte MLX-Variante; bei Bedarf überschreiben:
#   CATALOG_VLM_REPO=mlx-community/Qwen2.5-VL-7B-Instruct-4bit
VLM_REPO="${CATALOG_VLM_REPO:-mlx-community/Qwen2.5-VL-7B-Instruct-4bit}"

WITH_MODEL=0
DOCTOR=0
SKIP_BREW=0

usage() {
  cat <<EOF
Usage: ./catalog/scripts/bootstrap_mac.sh [options]

  --with-model   Qwen2.5-VL (MLX) nach $MODEL_ROOT laden
  --doctor       Nur prüfen, nichts installieren
  --skip-brew    Homebrew-Pakete überspringen
  -h, --help     Hilfe

Env:
  CATALOG_DATA_ROOT   Default: ~/CatalogData
  CATALOG_MODEL_ROOT  Default: ~/CatalogModels
  CATALOG_VLM_REPO    Default: $VLM_REPO
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-model) WITH_MODEL=1; shift ;;
    --doctor) DOCTOR=1; shift ;;
    --skip-brew) SKIP_BREW=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unbekanntes Argument: $1" >&2; usage; exit 1 ;;
  esac
done

log() { printf '==> %s\n' "$*"; }
ok() { printf '  OK  %s\n' "$*"; }
warn() { printf '  !!  %s\n' "$*"; }
fail() { printf '  XX  %s\n' "$*"; }

need_darwin() {
  [[ "$(uname -s)" == "Darwin" ]] || { echo "Nur für macOS." >&2; exit 1; }
}

need_apple_silicon() {
  local arch
  arch="$(uname -m)"
  if [[ "$arch" != "arm64" ]]; then
    warn "Kein Apple Silicon ($arch). MLX-Vision wird vermutlich nicht laufen."
  else
    ok "Apple Silicon ($arch)"
  fi
}

ensure_brew() {
  if command -v brew >/dev/null 2>&1; then
    ok "Homebrew: $(brew --prefix)"
    return
  fi
  log "Installiere Homebrew…"
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  if [[ -x /opt/homebrew/bin/brew ]]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  fi
}

brew_pkgs() {
  local pkgs=(
    python@3.12
    ffmpeg
    imagemagick
    libheif
    zbar
    libraw
    vips
    git
    curl
  )
  log "Homebrew-Pakete…"
  brew update
  brew install "${pkgs[@]}"
  ok "brew packages installed/up-to-date"
}

ensure_venv() {
  local py
  if command -v python3.12 >/dev/null 2>&1; then
    py=python3.12
  else
    py=python3
  fi
  log "Python-venv ($py) → $VENV"
  if [[ ! -d "$VENV" ]]; then
    "$py" -m venv "$VENV"
  fi
  # shellcheck disable=SC1091
  source "$VENV/bin/activate"
  python -m pip install --upgrade pip wheel setuptools
  python -m pip install -r "$REQ"
  ok "venv + requirements-mac.txt"
}

ensure_dirs() {
  log "CatalogData unter $DATA_ROOT"
  mkdir -p \
    "$DATA_ROOT"/{inbox,work,masters,sidecars,quarantine,manifests,reports} \
    "$DATA_ROOT"/derivatives/{highres,web,thumb,proxy,poster,keyframes}
  mkdir -p "$MODEL_ROOT"
  ok "Daten- und Modellordner"
}

download_model() {
  log "Lade Vision-Modell: $VLM_REPO → $MODEL_ROOT"
  # shellcheck disable=SC1091
  source "$VENV/bin/activate"
  python - <<PY
from huggingface_hub import snapshot_download
import os
repo = os.environ.get("CATALOG_VLM_REPO", "$VLM_REPO")
root = os.path.expanduser("$MODEL_ROOT")
path = snapshot_download(repo_id=repo, local_dir=f"{root}/{repo.replace('/', '__')}")
print(path)
PY
  ok "Modell geladen"
}

doctor() {
  local errors=0
  echo ""
  log "Doctor"
  need_darwin
  need_apple_silicon

  for c in brew python3 ffmpeg magick identify vips; do
    if command -v "$c" >/dev/null 2>&1; then
      ok "$c: $(command -v "$c")"
    else
      fail "fehlt: $c"
      errors=$((errors + 1))
    fi
  done
  # Homebrew liefert zbarimg/zbarcam, nicht zwingend ein Binary namens "zbar".
  if command -v zbarimg >/dev/null 2>&1; then
    ok "zbarimg: $(command -v zbarimg)"
  elif command -v zbar >/dev/null 2>&1; then
    ok "zbar: $(command -v zbar)"
  else
    fail "fehlt: zbarimg (brew install zbar)"
    errors=$((errors + 1))
  fi

  if [[ -x "$VENV/bin/python" ]]; then
    ok "venv: $VENV"
    # shellcheck disable=SC1091
    source "$VENV/bin/activate"
    python - <<'PY' || errors=$((errors + 1))
import importlib
mods = [
  "yaml", "PIL", "cv2", "numpy", "rawpy", "pyzbar",
  "easyocr", "mlx", "mlx_vlm", "huggingface_hub",
]
missing = []
for m in mods:
    try:
        importlib.import_module(m)
    except Exception as e:
        missing.append(f"{m}: {e}")
if missing:
    print("MISSING")
    for line in missing:
        print(" ", line)
    raise SystemExit(1)
print("imports ok")
PY
  else
    fail "venv fehlt: $VENV"
    errors=$((errors + 1))
  fi

  if [[ -d "$DATA_ROOT/inbox" ]]; then
    ok "CatalogData: $DATA_ROOT"
  else
    fail "CatalogData fehlt: $DATA_ROOT"
    errors=$((errors + 1))
  fi

  local model_dir
  model_dir="$MODEL_ROOT/${VLM_REPO//\//__}"
  if [[ -d "$model_dir" ]]; then
    ok "VLM-Modell: $model_dir"
  else
    warn "VLM-Modell noch nicht geladen ($model_dir) — ./catalog/scripts/bootstrap_mac.sh --with-model"
  fi

  if [[ -x "$VENV/bin/python" ]]; then
    "$VENV/bin/python" "$CATALOG/scripts/board.py" report >/dev/null && ok "board.py report"
  fi

  echo ""
  if [[ "$errors" -eq 0 ]]; then
    log "Doctor: alles bereit"
    return 0
  fi
  log "Doctor: $errors Problem(e)"
  return 1
}

main() {
  need_darwin
  need_apple_silicon

  if [[ "$DOCTOR" -eq 1 ]]; then
    doctor
    exit $?
  fi

  if [[ "$SKIP_BREW" -eq 0 ]]; then
    ensure_brew
    brew_pkgs
  else
    warn "--skip-brew gesetzt"
  fi

  ensure_venv
  ensure_dirs

  if [[ "$WITH_MODEL" -eq 1 ]]; then
    download_model
  else
    warn "Modell-Download übersprungen (später: --with-model)"
  fi

  doctor
  cat <<EOF

Fertig.
  activate:  source catalog/.venv/bin/activate
  board:     python catalog/scripts/board.py next
  inbox:     $DATA_ROOT/inbox
  models:    $MODEL_ROOT
EOF
}

main
