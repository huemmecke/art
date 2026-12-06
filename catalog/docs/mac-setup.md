# Mac Mini Setup — was wird gebraucht?

Zielmaschine: **Apple Silicon Mac Mini, 32 GB**. Alles lokal, kein Notion, keine Cloud-Vision nötig.

## Stack-Übersicht

| Bereich | Paket / Tool | Wofür |
|---|---|---|
| Runtime | Python 3.12 (Homebrew) | Pipeline + Board-CLI |
| Paketmanager | Homebrew | Systemlibs |
| Bild | Pillow, pillow-heif, OpenCV, NumPy | Rotate, Histogramm, Render |
| RAW | rawpy + LibRaw | RAW-Import / WB-Basis |
| Profile | ImageMagick / libvips | ICC, sRGB-Export |
| QR | pyzbar + zbar | Asset-ID |
| OCR-Jahr | EasyOCR *(Fallback)* oder Apple Vision | Entstehungsjahr |
| Video | ffmpeg / ffprobe | Capture-Meta (Datum/GPS), Proxy, Poster, Keyframes |
| Vision | MLX + mlx-vlm + Qwen2.5-VL-7B | Beschreibung/Keywords |
| Board | PyYAML + `board.py` | Tickets lokal |
| Optional | osxphotos | Export aus Fotos.app |

## Ein-Befehl-Install (Werkarchiv-Pfad)

Auf dem Mac Mini:

```bash
curl -fsSL https://raw.githubusercontent.com/huemmecke/art/cursor/catalog-pipeline-board-de5c/catalog/scripts/install_werkarchiv_mac.sh | bash
```

Oder lokal aus dem Repo:

```bash
chmod +x catalog/scripts/install_werkarchiv_mac.sh
./catalog/scripts/install_werkarchiv_mac.sh \
  "/Users/martinhuemmecke/Library/Mobile Documents/com~apple~CloudDocs/projekte/cursor/werkarchiv"
```

Das legt Code nach `…/werkarchiv`, Daten nach `~/CatalogData/werkarchiv`, Modelle nach `~/CatalogModels` (nicht in iCloud).

Nur Bootstrap im bereits geklonten Repo:

```bash
chmod +x catalog/scripts/bootstrap_mac.sh
./catalog/scripts/bootstrap_mac.sh --with-model
```

Nur prüfen:

```bash
./catalog/scripts/bootstrap_mac.sh --doctor
```

## Was das Skript macht
1. Prüft macOS + Apple Silicon  
2. Installiert Homebrew-Pakete (ffmpeg, zbar, libheif, imagemagick, …)  
3. Legt `catalog/.venv` an  
4. Installiert `requirements-mac.txt`  
5. Optional: lädt Qwen2.5-VL-7B (MLX) nach `~/CatalogModels/`  
6. Legt `~/CatalogData/{inbox,work,masters,derivatives,sidecars,quarantine,manifests,reports}` an  
7. Schreibt `doctor`-Report  

## Speicher grob
| Teil | Größe |
|---|---|
| Python-venv + Libs | ~1–3 GB |
| EasyOCR-Modelle | ~100–500 MB |
| Qwen2.5-VL-7B (quantisiert) | oft **~8–16 GB** |
| CatalogData (3000 Assets) | hängt von Originalen/Ableitungen ab |

## Nach dem Setup
```bash
source catalog/.venv/bin/activate
python catalog/scripts/board.py next
# Originale nach ~/CatalogData/inbox/ legen (USB/Export, nicht Share)
# Nach Katalog-Bau: lokale Beschreibungen
python catalog/scripts/vision_enrich.py
```

Vision-Details: `docs/vision.md`.

## Doppelklick-Start (Finder)

Im Ordner `catalog/`:

| Datei | Aktion |
|---|---|
| `Katalog-starten.command` | Ingest + `catalog.json` (+ unique Dateinamen) |
| `Katalog-reset-starten.command` | Ausgaben löschen, dann neu bauen |

Einmal ausführbar machen (falls macOS blockiert):

```bash
chmod +x catalog/Katalog-starten.command catalog/Katalog-reset-starten.command
xattr -d com.apple.quarantine catalog/Katalog-starten.command catalog/Katalog-reset-starten.command 2>/dev/null || true
```

Dann im Finder doppelklicken — es öffnet sich ein Terminal.

## Nicht im Bootstrap
- Cursor Desktop / Account  
- Adobe Lightroom  
- Automatischer Zugriff in die `.photoslibrary` (dafür später `osxphotos`-Export)  
