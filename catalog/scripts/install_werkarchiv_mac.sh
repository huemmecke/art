#!/usr/bin/env bash
# Installiert das Werkarchiv-Projekt auf dem Mac Mini in iCloud-Pfad.
set -euo pipefail

DEFAULT_ROOT="/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
PROJECT_ROOT="${1:-$DEFAULT_ROOT}"
REPO_URL="${CATALOG_REPO_URL:-https://github.com/huemmecke/art.git}"
REPO_BRANCH="${CATALOG_REPO_BRANCH:-cursor/catalog-pipeline-board-de5c}"
MODEL_ROOT="${CATALOG_MODEL_ROOT:-$HOME/CatalogModels}"
# Medien lieber lokal (nicht tief in iCloud syncen). Override möglich.
DATA_ROOT="${CATALOG_DATA_ROOT:-$HOME/CatalogData/werkarchiv}"
WITH_MODEL="${WITH_MODEL:-1}"

log() { printf '==> %s\n' "$*"; }
ok() { printf '  OK  %s\n' "$*"; }
warn() { printf '  !!  %s\n' "$*"; }

[[ "$(uname -s)" == "Darwin" ]] || { echo "Nur macOS." >&2; exit 1; }

log "Project root: $PROJECT_ROOT"
mkdir -p "$PROJECT_ROOT"
cd "$PROJECT_ROOT"

if [[ -d .git ]]; then
  ok "Git-Repo vorhanden"
  git fetch origin "$REPO_BRANCH" || true
  if git rev-parse --verify "origin/$REPO_BRANCH" >/dev/null 2>&1; then
    git checkout "$REPO_BRANCH" 2>/dev/null || git checkout -B "$REPO_BRANCH" "origin/$REPO_BRANCH"
    git pull --ff-only origin "$REPO_BRANCH" || true
  fi
elif [[ -f catalog/scripts/bootstrap_mac.sh ]]; then
  ok "catalog/ schon vorhanden (ohne .git)"
else
  log "Klone $REPO_URL ($REPO_BRANCH)…"
  # In vorhandenen Ordner klonen, falls leer oder nur Platzhalter
  if [[ -z "$(ls -A . 2>/dev/null | grep -v '^\.' || true)" ]]; then
    git clone --branch "$REPO_BRANCH" --single-branch "$REPO_URL" .
  else
    tmp="$(mktemp -d)"
    git clone --branch "$REPO_BRANCH" --single-branch "$REPO_URL" "$tmp/art"
    # catalog + Studio + Fonts übernehmen (kein volles .git nötig)
    rsync -a "$tmp/art/catalog/" "$PROJECT_ROOT/catalog/"
    rsync -a --delete --exclude node_modules --exclude .next \
      "$tmp/art/studio/" "$PROJECT_ROOT/studio/"
    rsync -a "$tmp/art/fonts/" "$PROJECT_ROOT/fonts/"
    cp -f "$tmp/art/.gitignore" "$PROJECT_ROOT/.gitignore" 2>/dev/null || true
    rm -rf "$tmp"
  fi
fi

# Studio nachziehen, falls Install früher nur catalog/ hatte
if [[ ! -f studio/package.json ]]; then
  log "Studio fehlt — hole studio/ + fonts/ vom Branch…"
  if [[ -f catalog/scripts/sync_studio_mac.sh ]]; then
    bash catalog/scripts/sync_studio_mac.sh || warn "Studio-Sync fehlgeschlagen"
  else
    tmp_studio="$(mktemp -d)"
    if git clone --branch "$REPO_BRANCH" --single-branch --depth 1 "$REPO_URL" "$tmp_studio/art"; then
      rsync -a --delete --exclude node_modules --exclude .next \
        "$tmp_studio/art/studio/" "$PROJECT_ROOT/studio/"
      rsync -a "$tmp_studio/art/fonts/" "$PROJECT_ROOT/fonts/"
      ok "studio/ + fonts/ übernommen"
    else
      warn "Studio-Clone fehlgeschlagen — später: siehe studio/README.md"
    fi
    rm -rf "$tmp_studio"
  fi
fi

if [[ ! -f catalog/scripts/bootstrap_mac.sh ]]; then
  echo "catalog/scripts/bootstrap_mac.sh fehlt in $PROJECT_ROOT" >&2
  exit 1
fi

chmod +x catalog/scripts/bootstrap_mac.sh
chmod +x catalog/scripts/sync_studio_mac.sh 2>/dev/null || true
chmod +x studio/Katalog-studio.command 2>/dev/null || true

cat > "$PROJECT_ROOT/catalog/config/local-paths.env" <<EOF
# Generiert $(date -u +%Y-%m-%dT%H:%MZ)
export CATALOG_PROJECT_ROOT="$PROJECT_ROOT"
export CATALOG_DATA_ROOT="$DATA_ROOT"
export CATALOG_MODEL_ROOT="$MODEL_ROOT"
EOF

ok "local-paths.env geschrieben"
warn "Datenroot: $DATA_ROOT (außerhalb iCloud empfohlen)"
warn "Modelle:   $MODEL_ROOT"

# shellcheck disable=SC1091
source "$PROJECT_ROOT/catalog/config/local-paths.env"
export CATALOG_DATA_ROOT CATALOG_MODEL_ROOT

BOOT_ARGS=()
if [[ "$WITH_MODEL" == "1" ]]; then
  BOOT_ARGS+=(--with-model)
fi

log "Starte bootstrap_mac.sh ${BOOT_ARGS[*]:-}"
"$PROJECT_ROOT/catalog/scripts/bootstrap_mac.sh" "${BOOT_ARGS[@]}"

# shellcheck disable=SC1091
source "$PROJECT_ROOT/catalog/.venv/bin/activate"
python "$PROJECT_ROOT/catalog/scripts/board.py" report || true

# README aus Repo übernehmen, falls vorhanden — sonst Kurzfassung
if [[ -f "$PROJECT_ROOT/studio/../README.md" ]] && grep -q "Werkarchiv" "$PROJECT_ROOT/README.md" 2>/dev/null; then
  ok "README.md vorhanden"
else
  cat > "$PROJECT_ROOT/README.md" <<EOF
# Werkarchiv (lokal)

Projektroot: \`$PROJECT_ROOT\`

Studio:
\`\`\`bash
cd "$PROJECT_ROOT/studio"
export CATALOG_DATA_ROOT=$DATA_ROOT
npm run studio
\`\`\`

Pipeline:
\`\`\`bash
source catalog/config/local-paths.env
source catalog/.venv/bin/activate
python catalog/scripts/board.py next
\`\`\`

Fotos-Export: \`bash catalog/scripts/export_art_studio_photos.sh\`
Docs: \`catalog/docs/mac-quickstart.md\` · \`catalog/docs/apple-photos-export.md\`
EOF
fi

cat <<EOF

Install fertig.
  cd "$PROJECT_ROOT"
  source catalog/config/local-paths.env
  source catalog/.venv/bin/activate
  python catalog/scripts/board.py next
  Inbox: $DATA_ROOT/inbox
EOF
