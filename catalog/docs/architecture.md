# Architektur — Katalog-Pipeline

## Zielpipeline
```text
inbox/
  → ingest (Manifest)
  → QR decode → asset_id  | quarantine bei Fehler
  → rotate (EXIF/Inhalt)
  → OCR year (creation_year, confidence)
  → preview resize
  → local VLM (Qwen2.5-VL 7B / MLX) → description, keywords
  → render derivatives (highres / web / thumb)
  → write sidecars (JSON + XMP)
  → report
```

Videos (Timelapse):
```text
video inbox → normalize/proxy/poster → keyframes → gleicher Foto-Pfad → video sidecar
```

## Verantwortlichkeiten
| Schicht | Tool | Tokenkosten |
|---|---|---|
| QR, OCR, Render, Rotate | Python | keine |
| Beschreibung/Keywords | Qwen2.5-VL 7B lokal | lokal/Strom |
| Ticketführung | board.py + Markdown | keine |
| Cursor | nur Specs/Debug | sparsam |

## Ordnerlayout (Soll)
```text
catalog-data/                 # lokal auf dem Mac, ggf. außerhalb von git
  inbox/
  work/
  masters/
  derivatives/
    highres/
    web/
    thumb/
  sidecars/
  quarantine/
  manifests/
  reports/
```

Pilotquelle im Repo: `uploads/huemmecke-art/inbox/` (nur Lesen/Test, keine Massen-Commits großer Derivate).

## ID-Regel
1. QR-Inhalt ist kanonisch
2. Sonst Quarantäne
3. Dateiname folgt `{asset_id}__{slug}.{ext}` erst nach erfolgreicher ID

## Mac Mini Constraints
- 32 GB Unified Memory → Qwen2.5-VL 7B quantisiert via MLX
- Vision nur auf Preview (~1024–1536 px lange Seite)
- Ableitungen immer vom Master, nicht vom Preview
