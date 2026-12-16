#!/usr/bin/env bash
# Holt studio/ (+ fonts/) vom PR-Branch in den lokalen werkarchiv-Ordner.
# Für Mac-Layouts ohne .git (nur catalog/ via älterem Install).
#
# Aufruf aus dem Project-Root (…/werkarchiv):
#   bash catalog/scripts/sync_studio_mac.sh
set -euo pipefail

REPO_URL="${CATALOG_REPO_URL:-https://github.com/huemmecke/art.git}"
BRANCH="${CATALOG_BRANCH:-cursor/studio-group-ui-de5c}"
REF="${CATALOG_STUDIO_REF:-$BRANCH}"

if [[ -d "$PWD/catalog" ]]; then
  ROOT="$PWD"
elif [[ -d "$PWD/../catalog" && -f "$PWD/package.json" ]]; then
  ROOT="$(cd "$PWD/.." && pwd)"
else
  echo "Fehler: bitte im werkarchiv-Root ausführen (erwarte catalog/)." >&2
  echo "Aktuell: $PWD" >&2
  exit 1
fi

[[ "$(uname -s)" == "Darwin" ]] || [[ -n "${ALLOW_NON_DARWIN:-}" ]] || {
  echo "Hinweis: Script ist für macOS gedacht (ALLOW_NON_DARWIN=1 zum Erzwingen)." >&2
}

command -v git >/dev/null 2>&1 || { echo "git fehlt." >&2; exit 1; }

copy_tree() {
  local src="$1" dest="$2"
  mkdir -p "$dest"
  if command -v rsync >/dev/null 2>&1; then
    rsync -a --delete --exclude node_modules --exclude .next --exclude '.DS_Store' "$src" "$dest"
  else
    # Fallback ohne rsync (z. B. minimale Linux-VMs)
    find "$dest" -mindepth 1 -maxdepth 1 ! -name node_modules ! -name .next -exec rm -rf {} +
    cp -a "$src". "$dest/"
  fi
}

echo "==> Project root: $ROOT"
echo "==> Quelle: $REPO_URL @ $REF"

tmp="$(mktemp -d)"
cleanup() { rm -rf "$tmp"; }
trap cleanup EXIT

# Shallow clone — Branch-Name ODER Commit-SHA
# Wichtig: `git ls-remote --heads … $REF` liefert Exit 0 auch ohne Treffer → nicht so prüfen.
if [[ "$REF" =~ ^[0-9a-fA-F]{7,40}$ ]]; then
  # Commit-SHA (GitHub erlaubt fetch by SHA)
  git clone --filter=blob:none --no-checkout "$REPO_URL" "$tmp/art"
  git -C "$tmp/art" fetch --depth 1 origin "$REF"
  git -C "$tmp/art" checkout --detach "$REF"
elif git ls-remote --exit-code --heads "$REPO_URL" "refs/heads/$REF" >/dev/null 2>&1; then
  git clone --branch "$REF" --single-branch --depth 1 "$REPO_URL" "$tmp/art"
else
  echo "FEHLER: REF weder Commit-SHA noch Branch: $REF" >&2
  echo "  Beispiel Branch: export CATALOG_STUDIO_REF=cursor/studio-group-ui-de5c" >&2
  exit 1
fi

if [[ ! -f "$tmp/art/studio/package.json" ]]; then
  echo "FEHLER: studio/package.json fehlt in $REF" >&2
  exit 1
fi

mkdir -p "$ROOT/studio" "$ROOT/fonts" "$ROOT/scripts" "$ROOT/catalog/config" "$ROOT/studio/config"
copy_tree "$tmp/art/studio/" "$ROOT/studio/"
if command -v rsync >/dev/null 2>&1; then
  rsync -a "$tmp/art/fonts/" "$ROOT/fonts/"
  # Archiv-Profil + Pipeline-Config (Vocab-Dropdowns im Studio)
  rsync -a "$tmp/art/catalog/config/" "$ROOT/catalog/config/"
else
  cp -a "$tmp/art/fonts/." "$ROOT/fonts/"
  mkdir -p "$ROOT/catalog/config"
  cp -a "$tmp/art/catalog/config/." "$ROOT/catalog/config/"
fi
# Garantiert: Profil auch unter studio/config (Dropdowns ohne catalog/config-Pfad)
if [[ -f "$tmp/art/catalog/config/archives/mh.yaml" ]]; then
  cp -f "$tmp/art/catalog/config/archives/mh.yaml" "$ROOT/studio/config/archive-profile.yaml"
fi
if [[ ! -f "$ROOT/studio/config/archive-profile.yaml" && -f "$ROOT/catalog/config/archives/mh.yaml" ]]; then
  cp -f "$ROOT/catalog/config/archives/mh.yaml" "$ROOT/studio/config/archive-profile.yaml"
fi
echo "    Archiv-Profil: $ROOT/studio/config/archive-profile.yaml$([ -f "$ROOT/studio/config/archive-profile.yaml" ] && echo " OK" || echo " FEHLT")"
echo "    Pipeline-Config: $ROOT/catalog/config/pipeline.yaml$([ -f "$ROOT/catalog/config/pipeline.yaml" ] && echo " OK" || echo " FEHLT")"

# Root-Launcher + Docs + Foto-Export-Skript
cp -f "$tmp/art/package.json" "$ROOT/package.json"
cp -f "$tmp/art/README.md" "$ROOT/README.md"
cp -f "$tmp/art/AGENTS.md" "$ROOT/AGENTS.md" 2>/dev/null || true
cp -f "$tmp/art/scripts/start-studio.mjs" "$ROOT/scripts/start-studio.mjs"
cp -f "$tmp/art/Katalog-studio.command" "$ROOT/Katalog-studio.command"
mkdir -p "$ROOT/catalog/scripts" "$ROOT/catalog/docs"
cp -f "$tmp/art/catalog/scripts/export_album_photos.sh" "$ROOT/catalog/scripts/" 2>/dev/null || true
cp -f "$tmp/art/catalog/scripts/export_art_studio_photos.sh" "$ROOT/catalog/scripts/" 2>/dev/null || true
cp -f "$tmp/art/catalog/scripts/export_art_hooks_photos.sh" "$ROOT/catalog/scripts/" 2>/dev/null || true
cp -f "$tmp/art/catalog/scripts/sync_studio_mac.sh" "$ROOT/catalog/scripts/" 2>/dev/null || true
cp -f "$tmp/art/catalog/scripts/studio_doctor_mac.sh" "$ROOT/catalog/scripts/" 2>/dev/null || true
cp -f "$tmp/art/catalog/scripts/repair_catalog_media_paths.py" "$ROOT/catalog/scripts/" 2>/dev/null || true
cp -f "$tmp/art/catalog/Katalog-fotos-export.command" "$ROOT/catalog/" 2>/dev/null || true
cp -f "$tmp/art/catalog/Katalog-fotos-export-hooks.command" "$ROOT/catalog/" 2>/dev/null || true
cp -f "$tmp/art/catalog/docs/apple-photos-export.md" "$ROOT/catalog/docs/" 2>/dev/null || true
cp -f "$tmp/art/catalog/docs/mac-quickstart.md" "$ROOT/catalog/docs/" 2>/dev/null || true
chmod +x "$ROOT/scripts/start-studio.mjs" "$ROOT/Katalog-studio.command" \
  "$ROOT/studio/Katalog-studio.command" \
  "$ROOT/catalog/scripts/export_album_photos.sh" \
  "$ROOT/catalog/scripts/export_art_studio_photos.sh" \
  "$ROOT/catalog/scripts/export_art_hooks_photos.sh" \
  "$ROOT/catalog/scripts/studio_doctor_mac.sh" \
  "$ROOT/catalog/Katalog-fotos-export.command" \
  "$ROOT/catalog/Katalog-fotos-export-hooks.command" 2>/dev/null || true

echo
echo "OK: studio/, fonts/, catalog/config/ und Root-Launcher aktualisiert"
echo
echo "1) Prüfen (soll works ≫ 1, kein fixtures):"
echo "  bash \"$ROOT/catalog/scripts/studio_doctor_mac.sh\""
echo "2) Start mit echten Daten:"
echo "  cd \"$ROOT\""
echo "  export CATALOG_DATA_ROOT=~/CatalogData/werkarchiv"
echo "  lsof -nP -iTCP:8787 -sTCP:LISTEN -t | xargs kill -9 2>/dev/null || true"
echo "  npm run studio"
echo "3) Browser NUR: http://127.0.0.1:8787/katalog"
echo "   (nicht Cursor-Cloud-Preview — das ist Demo-Fixtures)"
echo "4) Check:"
echo "  curl -s http://127.0.0.1:8787/api/info | python3 -m json.tool"
