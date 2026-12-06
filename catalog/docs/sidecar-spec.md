# Sidecar-Spec

Pro Asset zwei Dateien neben dem logischen Master:

- `{asset_id}.json` — canonical für Pipeline/Scripts
- `{asset_id}.xmp` — für Foto-Apps / Archiv

## JSON-Schema (v0)

```json
{
  "schema": "huemmecke.catalog.sidecar/v0",
  "asset_id": "MH-2024-ARTC-V02-woolhead-01",
  "media_type": "image",
  "source": {
    "original_path": "inbox/example.jpg",
    "captured_at": null,
    "ingested_at": "2026-12-05T20:00:00+01:00"
  },
  "identity": {
    "qr_raw": "MH-2024-ARTC-V02-woolhead-01",
    "qr_ok": true,
    "id_source": "qr"
  },
  "group": {
    "group_id": "MH-2024-ARTC-V02-woolhead-01",
    "role": "primary",
    "variant_index": 0,
    "members": ["MH-2024-ARTC-V02-woolhead-01", "MH-2024-ARTC-V02-woolhead-01__v1"]
  },
  "creation_year": {
    "value": 2024,
    "source": "ocr",
    "confidence": 0.86,
    "needs_review": false
  },
  "orientation": {
    "applied_degrees": 0,
    "exif_orientation": 1
  },
  "catalog": {
    "title": null,
    "description": "",
    "keywords": [],
    "work_group": "ARTC",
    "series": "Vol02",
    "language": "de"
  },
  "derivatives": {
    "master": "masters/MH-2024-ARTC-V02-woolhead-01.jpg",
    "highres": "derivatives/highres/MH-2024-ARTC-V02-woolhead-01.jpg",
    "web": "derivatives/web/MH-2024-ARTC-V02-woolhead-01.webp",
    "thumb": "derivatives/thumb/MH-2024-ARTC-V02-woolhead-01.jpg"
  },
  "models": {
    "vision": "Qwen2.5-VL-7B-MLX",
    "ocr": "easyocr|vision-kit",
    "processed_at": null
  },
  "review": {
    "flags": [],
    "notes": ""
  }
}
```

## Pflichtfelder v0
`schema`, `asset_id`, `media_type`, `identity.qr_ok`, `catalog.description`, `catalog.keywords`, `derivatives`, `models.processed_at`

## Video-Zusatz
Bei `media_type: "video"` zusätzlich:

```json
{
  "video": {
    "duration_sec": 0,
    "proxy": "derivatives/proxy/ID.mp4",
    "poster": "derivatives/poster/ID.jpg",
    "keyframes": ["derivatives/keyframes/ID_0001.jpg"]
  }
}
```

## Review-Flags
- `qr_missing`
- `qr_ambiguous`
- `year_uncertain`
- `blurry`
- `vision_failed`
