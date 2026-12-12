# Katalog-Spec (eine Datei)

Metadaten leben in **einer** Datei — nicht im Dateinamen und nicht als Sidecar-Schwarm.

## Kanonisch

```text
$CATALOG_DATA_ROOT/catalog.json
```

Darin: alle Werke, ihre Medien (Still / Framed / Video), nachpflegbare Felder.

## Dateinamen (unique)

```text
{work_id}.{ext}           # primary
{work_id}__v{n}.{ext}     # weitere Aufnahme
{work_id}__framed.{ext}   # gerahmte Ableitung
```

`build_work_sidecars.py` benennt beim Lauf um (default `--rename`).

## Schema `huemmecke.catalog/v0`

```json
{
  "schema": "huemmecke.catalog/v0",
  "updated_at": "2026-12-06T10:45:00+01:00",
  "run_id": "…",
  "work_count": 15,
  "asset_count": 28,
  "works": [
    {
      "work_id": "IMG_0614",
      "catalog": {
        "title": "IMG_0614",
        "work_group": "CAM",
        "series": null,
        "slug": "img-0614",
        "number": null,
        "technique": null,
        "description": "",
        "keywords": [],
        "language": "de"
      },
      "creation_year": {
        "value": null,
        "source": null,
        "confidence": null,
        "needs_review": true
      },
      "technique": {
        "value": null,
        "source": null,
        "needs_review": true
      },
      "members": {
        "stills": [
          {
            "asset_id": "IMG_0614",
            "path": "work/IMG_0614.jpeg",
            "legacy_name": "IMG_0614.jpeg",
            "role": "still",
            "variant_index": 0
          },
          {
            "asset_id": "IMG_0614__v2",
            "path": "work/IMG_0614__v2.jpeg",
            "legacy_name": "IMG_0614 (2).jpeg",
            "role": "still",
            "variant_index": 2
          }
        ],
        "framed": [],
        "videos": []
      },
      "enrichment": {
        "year_needs_review": true,
        "technique_needs_review": true,
        "link_videos_needs_review": false,
        "notes": "Kamera-Batch — Jahr/Technik/WV-Rename nachpflegen"
      }
    }
  ]
}
```

## Vision- & Capture-Felder

`vision_enrich.py` füllt `catalog.title` / `description` / `keywords` und optional `technique` (`source: vision`).  
`assign_work_ids.py` setzt `creation_year` + `capture.*` und vergibt `MH-{JAHR}-{UID}`:

| Medium | Datum | Ort |
|---|---|---|
| Still | EXIF `DateTimeOriginal` | optional EXIF-GPS |
| Video (MOV/MP4) | QuickTime `creationdate` via ffprobe | `location.ISO6709` → `capture.location` |

Beispiel Video-Capture:

```json
"capture": {
  "datetime": "2022-03-15T19:21:38+01:00",
  "source": "quicktime",
  "location": {
    "lat": 51.5868,
    "lon": 8.1867,
    "alt": 0.0,
    "accuracy_m": 4.75,
    "source": "quicktime"
  },
  "device": { "make": "Apple", "model": "iPhone 11 Pro" },
  "id_scheme": "artist_year_uid",
  "artist_prefix": "MH",
  "content_uid": "…"
}
```

Details: `docs/video-meta.md`. Manuelle Werte bleiben erhalten; Meta nie in den Dateinamen schreiben.

## Pointer & Frontal

```json
"also_on": ["MH-2022-SHEETUID"],
"presentation": {
  "frontal_asset_id": "MH-2022-ABCD__frontal",
  "status": "ok",
  "confidence": 0.82,
  "source": "auto",
  "needs_review": false,
  "notes": ""
}
```

- `also_on` — Gruppenfoto-Verweise (Review-UI / manuell); Pipeline erhält sie  
- `presentation` — nur aus nahezu frontaler Quelle: entzerren + freistellen  
- Datei: `work/ready/{id}__frontal.png` (sonst `status: unavailable`)  

Siehe `docs/presentation.md`, `docs/multi-work-photos.md`.

## Nachpflegen

Jahr, Technik, Beschreibung, Keywords, `also_on`, Frontal nur in `catalog.json` (oder Review-UI).  
Erneuter Pipeline-Lauf behält gesetzte Werte (Merge).

## Optional

`--split` schreibt zusätzlich `sidecars/works/{work_id}.json` (Debug).  
XMP pro Asset bleibt später optional für Foto-Apps.
