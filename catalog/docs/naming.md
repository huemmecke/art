# Dateibenennung = Werkverzeichnis-Logik

Die **Werkverzeichnis-ID** ist die einzige kanonische Identität.  
Dateinamen, Ordner, Sidecars und Ableitungen werden daraus abgeleitet — nicht aus Kamera-Namen (`IMG_0614`).

Die ID folgt der **bereits gelebten Ablage** auf der Site (`uploads/huemmecke-art/inbox/`), nur normalisiert und QR-tauglich.

## 0. Bestehende Praxis (Quelle der Wahrheit)

| Alt (heute im Repo) | Bedeutung |
|---|---|
| `MH_artcards-scan_2024_Vol02_woolhead01.jpg` | MH · Artcards · Jahr · **Vol** · **Titel+Nr** |
| `MH_artcards-scan_2024_Vol01_harbour01.jpg` | dasselbe Schema, Vol01 |
| `MH_print_red-warrior01.jpg` | MH · Print/Rote Serie · Titel+Nr |
| `MH_print_fall01.jpg` | dasselbe |

Werkgruppen auf [arbeiten.html](https://www.huemmecke.art/arbeiten.html):  
**Rote Serie**, **Kraftkarton-Artcards** (Volumen), **won't quit tryin'**, **Inner Times**, **Letter Landscapes**.

Regel daraus: Identität = **Werkgruppe + (Vol) + Werktitel + Nr**, nicht eine künstliche Motiv-Serie wie `WOOL`.

## 1. Werkverzeichnis-ID (Asset)

```text
MH-{JAHR}-{WG}[-{VOL}]-{SLUG}[-{NR}]
```

| Teil | Bedeutung | Beispiele |
|---|---|---|
| `MH` | Martin Hümmecke | fest |
| `JAHR` | Entstehungsjahr | `2024` |
| `WG` | Werkgruppe | `ARTC`, `PRINT`, `WQT`, `INNR`, `LETR`, `TL` |
| `VOL` | Volumen (nur Artcards) | `V01`, `V02`, `V07` |
| `SLUG` | Werktitel, lowercase kebab | `woolhead`, `harbour`, `red-warrior` |
| `NR` | Laufnummer im Titel (wenn vorhanden) | `01`, `02` |

**Beispiele (1:1 aus Bestand)**

| Bestand | WV-ID |
|---|---|
| `MH_artcards-scan_2024_Vol02_woolhead01.jpg` | `MH-2024-ARTC-V02-woolhead-01` |
| `MH_artcards-scan_2024_Vol02_mindofwool.jpg` | `MH-2024-ARTC-V02-mindofwool` |
| `MH_artcards-scan_2024_Vol01_harbour01.jpg` | `MH-2024-ARTC-V01-harbour-01` |
| `MH_artcards-scan_2024_Vol03_spiralmind.jpg` | `MH-2024-ARTC-V03-spiralmind` |
| `MH_print_red-warrior01.jpg` | `MH-2024-PRINT-red-warrior-01` |
| `MH_print_fall01.jpg` | `MH-2024-PRINT-fall-01` |
| Timelapse | `MH-2024-TL-studio-01` |

### Werkgruppen-Codes

| Code | Werkgruppe |
|---|---|
| `ARTC` | Kraftkarton-Artcards |
| `PRINT` | Rote Serie / Prints |
| `WQT` | won't quit tryin’ |
| `INNR` | Inner Times |
| `LETR` | Letter Landscapes |
| `TL` | Timelapse / Prozessvideo |
| `MISC` | noch unzugeordnet |

### Was bewusst *nicht* in der ID steckt

- Motiv-Cluster wie `WOOL` / `HARB` — das waren zu grobe Serien-Codes und würden `woolhead`, `woolpack`, `mindofwool` falsch zusammenwerfen.
- Scan-/Medium-Wörter (`artcards-scan`) → gehören in Sidecar (`source.capture_type`), nicht in die ID.
- Foto-Varianten derselben Arbeit → `__vN` am Dateinamen, gleiche WV-ID.

### Auto-ID (Kamera-Batch, ohne QR / ohne WV-Titel)

```text
MH-{JAHR}-{UID}
```

| Teil | Bedeutung |
|---|---|
| `MH` | Künstler-Präfix (**unique pro Künstler** — nie ohne Präfix, nie fremdes Kürzel) |
| `JAHR` | aus EXIF `DateTimeOriginal` (sonst Datei-mtime, sonst `XXXX`) |
| `UID` | 8-Zeichen Content-Hash der Primary-Datei (stabil, kollisionssicher im Künstler-Raum) |

**Wichtig:** Titel, Beschreibung, Keywords, Technik stehen **nur** in `catalog.json` — nicht im Dateinamen.  
Vision-Slugs / `MH-TEMP-hase-…` sind veraltet.

Skript: `python catalog/scripts/assign_work_ids.py`

## 2. Dateinamen

### Master / Ready
```text
{WV-ID}.{ext}
{WV-ID}__v{n}.{ext}          # weitere Aufnahme derselben Arbeit
```

Beispiele:
- `MH-2024-ARTC-V02-woolhead-01.jpg`
- `MH-2024-ARTC-V02-woolhead-01__v1.jpg`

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

Gruppe = **eine Werkverzeichnis-Nummer** (ein Werk); mehrere Fotos = Varianten `__v1`, `__v2`.  
Gruppenfoto = **eigene unique ID**; Einzelwerke pointen per `also_on` darauf — siehe `docs/multi-work-photos.md`.

## 3. Ablage (flach)

```text
work/ready/
  MH-2024-ARTC-V02-woolhead-01.jpg
  MH-2024-ARTC-V02-woolhead-01__v1.jpg
  MH-2022-8HPZMSM4.mov
masters/MH-2024-ARTC-V02-woolhead-01.jpg
derivatives/web/MH-2024-ARTC-V02-woolhead-01__web.webp
```

Kein Unterordner pro Werk — ID steckt im Dateinamen.

## 4. Abbildung aus Kamera-Batch (ohne QR)

1. `IMG_0614` + `(1)/(2)` → **Gruppe** (zusammen)
2. Review / Vision / manuell: Gruppe → WV-ID (`WG` + optional `VOL` + `SLUG` + `NR`)
3. Rename: `IMG_0614*` → `MH-2024-ARTC-V02-….`
4. Sidecar `asset_id` + `group.group_id` = WV-ID

Mit QR später: QR enthält exakt die WV-ID → Schritt 2 entfällt.

## 5. Sidecar-Felder (neben der ID)

| Feld | Beispiel | Rolle |
|---|---|---|
| `asset_id` | `MH-2024-ARTC-V02-woolhead-01` | kanonisch |
| `catalog.title` | `Woolhead` | Anzeige |
| `catalog.series` / `volume` | `Vol02` | Volumen lesbar |
| `catalog.work_group` | `ARTC` | Werkgruppe |
| `source.legacy_name` | `MH_artcards-scan_2024_Vol02_woolhead01.jpg` | Rückverweis |

## 6. Datum / Technik / Vision → catalog.json, nicht Dateiname

Kanonische Metadaten-Datei: **`$CATALOG_DATA_ROOT/catalog.json`**.  
Entstehungsjahr (EXIF), Technik, Beschreibung, Keywords, Titel — alles dort.  
Optional Debug: `sidecars/works/{work_id}.json` via `--split`.

Still + Framed (+ später Timelapse) hängen über `members` am selben `work_id`.

Siehe `sidecar-spec.md` und `python catalog/scripts/build_work_sidecars.py`.

## 7. Regeln (kurz)

1. **ID unique pro Künstler** (Namensraum `MH-…`)  
2. Ein Werk = eine ID; Varianten = `__vN`  
3. Dateiname = ID; Meta nur in `catalog.json`  
4. Kamera-Batch: Auto-ID `MH-{JAHR}-{UID}` (EXIF + Hash)  
5. Kanonische WV-IDs mit WG/Slug, sobald Werkgruppe/Titel klar  
6. Artcards: Volumen Teil der kanonischen WV-ID (`V01` …)  
7. Keine `IMG_…` in `masters/` / Website-Exports  
8. Legacy-Namen als `source.legacy_name` / `legacy_name` erhalten  
