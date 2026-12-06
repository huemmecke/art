# Sidecar-Spec

Metadaten leben in Sidecars — nicht im Dateinamen.  
Entstehungsjahr, Technik, Beschreibung und die Verknüpfung Still/Framed/Video werden hier nachgepflegt.

## Dateien

| Datei | Rolle |
|---|---|
| `sidecars/{asset_id}.json` | eine Mediendatei (Foto, Framed, Video) |
| `sidecars/works/{work_id}.json` | **ein Werk** inkl. aller zugehörigen Medien |
| `sidecars/works/_index.json` | Übersicht aller Werke |
| `{asset_id}.xmp` | optional für Foto-Apps |

`work_id` = Werkverzeichnis-ID (siehe `naming.md`).  
Asset-IDs: `{work_id}`, `{work_id}__framed`, `{work_id}__vN`, Timelapse `{work_id}`.

## Work-Sidecar (`huemmecke.catalog.work/v0`)

```json
{
  "schema": "huemmecke.catalog.work/v0",
  "work_id": "MH-2024-ARTC-V02-woolhead-01",
  "catalog": {
    "title": "Woolhead",
    "work_group": "ARTC",
    "series": "Vol02",
    "slug": "woolhead",
    "number": "01",
    "technique": null,
    "description": "",
    "keywords": [],
    "language": "de"
  },
  "creation_year": {
    "value": 2024,
    "source": "filename",
    "confidence": 0.9,
    "needs_review": false
  },
  "technique": {
    "value": null,
    "source": null,
    "needs_review": true
  },
  "members": {
    "stills": [
      {"asset_id": "MH-2024-ARTC-V02-woolhead-01", "path": "…", "role": "still"}
    ],
    "framed": [
      {"asset_id": "MH-2024-ARTC-V02-woolhead-01__framed", "path": "…", "role": "framed"}
    ],
    "videos": []
  },
  "enrichment": {
    "year_needs_review": false,
    "technique_needs_review": true,
    "link_videos_needs_review": false,
    "notes": ""
  },
  "updated_at": "2026-12-06T10:00:00+01:00"
}
```

## Asset-Sidecar (`huemmecke.catalog.sidecar/v0`)

```json
{
  "schema": "huemmecke.catalog.sidecar/v0",
  "asset_id": "MH-2024-ARTC-V02-woolhead-01",
  "work_id": "MH-2024-ARTC-V02-woolhead-01",
  "media_type": "image",
  "source": {
    "original_path": "uploads/huemmecke-art/inbox/MH_artcards-scan_2024_Vol02_woolhead01.jpg",
    "legacy_name": "MH_artcards-scan_2024_Vol02_woolhead01.jpg",
    "captured_at": null,
    "ingested_at": "2026-12-06T10:00:00+01:00"
  },
  "identity": {
    "qr_raw": null,
    "qr_ok": false,
    "id_source": "legacy_filename"
  },
  "work": {
    "work_id": "MH-2024-ARTC-V02-woolhead-01",
    "role": "still",
    "members": {
      "stills": ["MH-2024-ARTC-V02-woolhead-01"],
      "framed": ["MH-2024-ARTC-V02-woolhead-01__framed"],
      "videos": []
    }
  },
  "creation_year": {
    "value": 2024,
    "source": "filename",
    "confidence": 0.9,
    "needs_review": false
  },
  "technique": {
    "value": null,
    "source": null,
    "needs_review": true
  },
  "orientation": {
    "applied_degrees": 0,
    "exif_orientation": null
  },
  "catalog": {
    "title": "Woolhead",
    "description": "",
    "keywords": [],
    "work_group": "ARTC",
    "series": "Vol02",
    "language": "de"
  },
  "derivatives": {
    "master": null,
    "highres": null,
    "web": null,
    "thumb": null,
    "framed": null
  },
  "models": {
    "vision": null,
    "ocr": null,
    "processed_at": null
  },
  "review": {
    "flags": ["technique_needs_review"],
    "notes": ""
  }
}
```

## Nachpflegen (ohne Rename)

| Feld | Initial | Später |
|---|---|---|
| `creation_year` | aus Dateiname wenn möglich, sonst `needs_review` | OCR / Review |
| `technique` | immer `null` + Flag | manuell / Vision |
| `catalog.description` / `keywords` | leer | Vision |
| `members.videos` | leer / unlinked TL | manuell Werk zuordnen |

Dateinamen bleiben die WV-ID. Datum und Technik ändern nur das Sidecar.

## Pflichtfelder v0
`schema`, `asset_id` bzw. `work_id`, `media_type` (Assets), `creation_year`, `technique`, `catalog`, `members` (Works)

## Video-Zusatz
Bei `media_type: "video"`:

```json
{
  "video": {
    "duration_sec": null,
    "proxy": null,
    "poster": null,
    "keyframes": [],
    "linked_work_id": null
  }
}
```

## Review-Flags
- `year_needs_review`
- `technique_needs_review`
- `parse_uncertain`
- `qr_missing` / `qr_ambiguous`
- `blurry` / `vision_failed`
