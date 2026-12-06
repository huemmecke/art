# Dateibenennung = Werkverzeichnis-Logik

Die **Werkverzeichnis-ID** ist die einzige kanonische Identität.  
Dateinamen, Ordner, Sidecars und Ableitungen werden daraus abgeleitet — nicht umgekehrt aus `IMG_0614`.

## 1. Werkverzeichnis-ID (Asset)

```text
MH-{JAHR}-{SERIE}-{NR}
```

| Teil | Bedeutung | Beispiele |
|---|---|---|
| `MH` | Martin Hümmecke | fest |
| `JAHR` | Entstehungsjahr (4 Ziffern) | `2024` |
| `SERIE` | Kurzcode Serie/Thema | `WOOL`, `HARB`, `PRINT`, `WQT` |
| `NR` | laufende Nummer in Serie/Jahr | `01`, `02` |

**Beispiele**
- `MH-2024-WOOL-01` ← Woolhead / Vol02
- `MH-2024-HARB-01` ← Harbour 01
- `MH-2024-PRINT-RW-01` ← Red Warrior 01 (oder Serie `RW`)
- Timelapse: `MH-TL-2024-STUDIO-01`

### Serien-Codes (Startset, erweiterbar)

| Code | Serie |
|---|---|
| `ARTC` | Kraftkarton-Artcards (Vol-übergreifend, optional + Vol in Sidecar) |
| `WOOL` | Wool-/Textil-Motive in Artcards |
| `HARB` | Harbour / Hafen |
| `PRINT` | Print / Rote Serie allgemein |
| `RW` | Red Warrior |
| `FALL` | Fall |
| `WQT` | won’t quit tryin’ |
| `INNR` | Inner Times |
| `LETR` | Letter Landscapes |
| `STUDIO` | Studio / Prozess |
| `MISC` | noch unzugeordnet |

Solange Jahr/Serie unklar: Interim-ID `MH-TEMP-{laufnr}` oder Gruppenordner bleibt `IMG_….` bis Review — **Endname erst nach Katalogzuordnung**.

## 2. Dateinamen

### Master / Ready
```text
{WV-ID}.{ext}
{WV-ID}__v{n}.{ext}          # Variante derselben Arbeit (andere Aufnahme)
{WV-ID}__{slug}.{ext}        # optional sprechender Slug
```

Beispiele:
- `MH-2024-WOOL-01.jpg`
- `MH-2024-WOOL-01__v1.jpg`
- `MH-2024-WOOL-01__woolhead.jpg`

### Ableitungen
```text
{WV-ID}__web.webp
{WV-ID}__thumb.jpg
{WV-ID}__highres.jpg
{WV-ID}__framed.png
{WV-ID}__proxy.mp4
{WV-ID}__poster.jpg
```

### Sidecars / Gruppe
```text
sidecars/{WV-ID}.json
sidecars/{WV-ID}.xmp
sidecars/groups/{WV-ID}.json
```

Gruppe = **eine Werkverzeichnis-Nummer**; mehrere Fotos derselben Arbeit = Varianten `__v1`, `__v2` unter derselben ID.

## 3. Ordner

```text
work/ready/{WV-ID}/
  MH-2024-WOOL-01.jpg        # primary
  MH-2024-WOOL-01__v1.jpg
masters/MH-2024-WOOL-01.jpg
derivatives/web/MH-2024-WOOL-01__web.webp
```

## 4. Abbildung aus Kamera-Batch (ohne QR)

1. `IMG_0614` + `(1)/(2)` → **Gruppe** (zusammen)
2. Review / Vision / manuell: Gruppe → Werkverzeichnis-ID  
3. Rename: `IMG_0614*` → `MH-2024-….`  
4. Sidecar `asset_id` + `group.group_id` = WV-ID

Mit QR später: QR enthält exakt die WV-ID → Schritt 2 entfällt.

## 5. Mapping Legacy → WV

| Alt | Neu (Vorschlag) |
|---|---|
| `MH_artcards-scan_2024_Vol02_woolhead01.jpg` | `MH-2024-WOOL-01` |
| `MH_print_red-warrior01.jpg` | `MH-2024-RW-01` |
| `MH_artcards-scan_2024_Vol01_harbour01.jpg` | `MH-2024-HARB-01` |

Volumen (`Vol02`) bleibt Metadatum im Sidecar (`catalog.series` / `volume`), nicht zwingend in der ID.

## 6. Regeln (kurz)
1. Eine Arbeit = eine WV-ID  
2. Mehrere Aufnahmen derselben Arbeit = `__vN`, gleiche Gruppe  
3. Keine `IMG_…` in `masters/` / Website-Exports  
4. Jahr aus OCR/EXIF/Review, Serie aus Zuordnung, Nummer fortlaufend je Serie+Jahr  
