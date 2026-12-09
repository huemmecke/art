# Apple Fotos → Arbeitsordner (osxphotos)

Ausgewählte Alben aus der **Fotos**-App auf dem Mac Mini exportieren, ohne die ganze Mediathek lokal zu spiegeln.

**zsh:** Keine Paste-Kommentare mit `1)` — sonst `parse error near ')'`. Nur nackte Befehle.

## Zielordner

| Was | Pfad |
|---|---|
| Album in Fotos | `Art_Studio` |
| Export-Ziel | `/Users/martinhuemmecke/Desktop/art/art-studio` |
| Pipeline-Inbox (danach) | `~/CatalogData/werkarchiv/inbox/` |

iCloud: Originale nur für den Export nachladen (`--download-missing`). „Originale auf diesen Mac laden“ ist nicht nötig.

## Schnell: gespeichertes Skript

Aus dem werkarchiv-Root:

```bash
bash catalog/scripts/export_art_studio_photos.sh
```

Varianten:

```bash
bash catalog/scripts/export_art_studio_photos.sh update
bash catalog/scripts/export_art_studio_photos.sh full
bash catalog/scripts/export_art_studio_photos.sh uuid
```

Doppelklick: `catalog/Katalog-fotos-export.command`  
(`update` = fehlende nachziehen, `full` = erstlaufähnlich, `uuid` = eindeutige Dateinamen)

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

## Album exportieren — Terminalbefehle

### Standard / Fortsetzen (empfohlen)

```bash
osxphotos export /Users/martinhuemmecke/Desktop/art/art-studio \
  --album "Art_Studio" \
  --skip-edited \
  --download-missing \
  --update \
  --verbose
```

### Erster Lauf ohne --update

```bash
osxphotos export /Users/martinhuemmecke/Desktop/art/art-studio \
  --album "Art_Studio" \
  --skip-edited \
  --download-missing \
  --verbose
```

### Namenskollisionen (UUID im Dateinamen)

```bash
osxphotos export /Users/martinhuemmecke/Desktop/art/art-studio \
  --album "Art_Studio" \
  --skip-edited \
  --download-missing \
  --filename "{original_name}_{uuid}" \
  --verbose
```

### Anzahl prüfen

```bash
ls /Users/martinhuemmecke/Desktop/art/art-studio | wc -l
open /Users/martinhuemmecke/Desktop/art/art-studio
```

Hinweise: „File exists“ = Datei schon im Ziel (unkritisch). Bei ~900 Dateien + iCloud lange Laufzeit; `--verbose` zeigt `(n/948)`.

## Weiter in die Katalog-Pipeline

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
