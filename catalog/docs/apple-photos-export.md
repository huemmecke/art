# Apple Fotos → Arbeitsordner (osxphotos)

Ausgewählte Alben aus der **Fotos**-App auf dem Mac Mini exportieren, ohne die ganze Mediathek lokal zu spiegeln.

## Zielordner (aktuell)

| Was | Pfad |
|---|---|
| Album in Fotos | `Art_Studio` |
| Export-Ziel | `/Users/martinhuemmecke/Desktop/art/art-studio` |
| Pipeline-Inbox (danach) | `~/CatalogData/werkarchiv/inbox/` |

iCloud: Es reicht, Originale **für den Export** nachzuladen (`--download-missing`). Einstellung „Originale auf diesen Mac laden“ ist nicht nötig.

## Einmalig: osxphotos installieren

Keine Kommentarzeilen mit `1)` in zsh pasten (sonst `parse error near ')'`). Befehle **einzeln**:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Der Download der `uv`-Binary kann länger dauern und ohne Fortschrittsbalken wirken — warten oder mit Progress:

```bash
curl -L --progress-bar https://astral.sh/uv/install.sh | sh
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

Falls `osxphotos` nicht gefunden wird:

```bash
export PATH="$HOME/.local/bin:$PATH"
osxphotos --version
```

Alternative ohne uv:

```bash
brew tap RhetTbull/osxphotos
brew install osxphotos
```

Beim ersten Lauf: macOS-Dialog **Fotos-Zugriff** erlauben.

## Album exportieren

```bash
osxphotos export /Users/martinhuemmecke/Desktop/art/art-studio \
  --album "Art_Studio" \
  --skip-edited \
  --download-missing \
  --verbose
```

Bei ~900 Dateien + iCloud kann das lange dauern; `--verbose` sollte fortlaufend `(n/948)` o. ä. zeigen.

### Bereits vorhandene Dateien („File exists“)

Fehler wie *couldn’t be copied … because an item with the same name already exists* bedeuten: die Datei liegt schon im Ziel (z. B. früherer Teil-Export). Unkritisch.

Lauf zu Ende bringen oder mit Update nur Fehlende nachziehen:

```bash
osxphotos export /Users/martinhuemmecke/Desktop/art/art-studio \
  --album "Art_Studio" \
  --skip-edited \
  --download-missing \
  --update \
  --verbose
```

Wenn zwei verschiedene Assets denselben `IMG_….HEIC`-Namen haben:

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

## Weiter in die Katalog-Pipeline

Inhalt nach der Inbox kopieren (oder verschieben), dann Ingest:

```bash
cp -n /Users/martinhuemmecke/Desktop/art/art-studio/* ~/CatalogData/werkarchiv/inbox/
# oder gezielt nur neue Dateien

cd "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
source catalog/config/local-paths.env
source catalog/.venv/bin/activate
python catalog/scripts/ingest.py
```

Details: [ingest.md](ingest.md), [overview.md](overview.md).

## Manuell ohne Terminal

In Fotos: Album öffnen → auswählen → **Original herunterladen** →  
**Ablage → Exportieren → Unveränderte Originale** → Zielordner.  
Weniger geeignet für große Alben; oft werden nur lokal vorhandene Originale exportiert.
