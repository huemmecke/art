# Apple Fotos → Arbeitsordner (osxphotos)

Ausgewählte Alben aus der **Fotos**-App auf dem Mac Mini exportieren, ohne die ganze Mediathek lokal zu spiegeln.

**zsh:** Keine Paste-Kommentare mit `1)` — sonst `parse error near ')'`. Nur nackte Befehle.

## Alben / Zielordner

| Album in Fotos | Export-Ziel |
|---|---|
| `Art_Studio` | `/Users/martinhuemmecke/Desktop/art/art-studio` |
| `Art_hooks` | `/Users/martinhuemmecke/Desktop/art/art_hooks` |

Pipeline-Inbox danach: `~/CatalogData/werkarchiv/inbox/`

iCloud: Originale nur für den Export nachladen (`--download-missing`). „Originale auf diesen Mac laden“ ist nicht nötig.

## Schnell: gespeicherte Skripte

Aus dem werkarchiv-Root:

```bash
bash catalog/scripts/export_art_hooks_photos.sh
```

```bash
bash catalog/scripts/export_art_studio_photos.sh
```

Generisch:

```bash
bash catalog/scripts/export_album_photos.sh Art_hooks /Users/martinhuemmecke/Desktop/art/art_hooks
bash catalog/scripts/export_album_photos.sh Art_Studio /Users/martinhuemmecke/Desktop/art/art-studio update
```

Modes: `update` (Default) · `full` · `uuid`

Doppelklick:
- `catalog/Katalog-fotos-export-hooks.command` → Art_hooks
- `catalog/Katalog-fotos-export.command` → Art_Studio

## Einmalig: osxphotos installieren

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

```bash
source "$HOME/.local/bin/env"
```

```bash
uv tool install --python 3.13 osxphotos
```

```bash
osxphotos --version
```

Falls nicht gefunden:

```bash
export PATH="$HOME/.local/bin:$PATH"
osxphotos --version
```

Alternative:

```bash
brew tap RhetTbull/osxphotos
brew install osxphotos
```

Beim ersten Lauf: macOS-Dialog **Fotos-Zugriff** erlauben.

## Art_hooks — Terminalbefehle

```bash
mkdir -p /Users/martinhuemmecke/Desktop/art/art_hooks
export PATH="$HOME/.local/bin:$PATH"
```

```bash
osxphotos export /Users/martinhuemmecke/Desktop/art/art_hooks \
  --album "Art_hooks" \
  --skip-edited \
  --download-missing \
  --update \
  --verbose
```

Erster Lauf ohne `--update`:

```bash
osxphotos export /Users/martinhuemmecke/Desktop/art/art_hooks \
  --album "Art_hooks" \
  --skip-edited \
  --download-missing \
  --verbose
```

Namenskollisionen:

```bash
osxphotos export /Users/martinhuemmecke/Desktop/art/art_hooks \
  --album "Art_hooks" \
  --skip-edited \
  --download-missing \
  --filename "{original_name}_{uuid}" \
  --verbose
```

```bash
ls /Users/martinhuemmecke/Desktop/art/art_hooks | wc -l
open /Users/martinhuemmecke/Desktop/art/art_hooks
```

## Art_Studio — Terminalbefehle

```bash
osxphotos export /Users/martinhuemmecke/Desktop/art/art-studio \
  --album "Art_Studio" \
  --skip-edited \
  --download-missing \
  --update \
  --verbose
```

```bash
ls /Users/martinhuemmecke/Desktop/art/art-studio | wc -l
open /Users/martinhuemmecke/Desktop/art/art-studio
```

Hinweise: „File exists“ = Datei schon im Ziel (unkritisch). Große Alben + iCloud brauchen Zeit; `--verbose` zeigt Fortschritt.

## Weiter in die Katalog-Pipeline

```bash
cp -n /Users/martinhuemmecke/Desktop/art/art_hooks/* ~/CatalogData/werkarchiv/inbox/
```

```bash
cp -n /Users/martinhuemmecke/Desktop/art/art-studio/* ~/CatalogData/werkarchiv/inbox/
```

```bash
cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
source catalog/config/local-paths.env
source catalog/.venv/bin/activate
python catalog/scripts/ingest.py
```

Details: [ingest.md](ingest.md), [overview.md](overview.md), [mac-quickstart.md](mac-quickstart.md).

## Manuell ohne Terminal

In Fotos: Album → **Original herunterladen** → **Ablage → Exportieren → Unveränderte Originale**.  
Weniger geeignet für große Alben.
