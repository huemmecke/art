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
video inbox
  → ingest (.mov/.mp4)
  → QuickTime-Meta (creationdate, ISO6709 GPS) → catalog.json capture.*
  → normalize/proxy/poster (M5)
  → keyframes → gleicher Foto-Pfad → video sidecar
```

Capture-Lesen: `scripts/media_meta.py` + `assign_work_ids.py` (siehe `docs/video-meta.md`).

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

## ID- / Namensregel (Werkverzeichnis)
Siehe `docs/naming.md`.

1. Kanonisch: Werkverzeichnis-ID `MH-{JAHR}-{WG}[-{VOL}]-{SLUG}[-{NR}]`  
   (Spiegel der bestehenden Ablage: Artcards+Vol+Titel, Print+Titel — nicht Motiv-Codes wie `WOOL`)
2. QR (wenn vorhanden) = genau diese ID
3. Ohne QR: Interim-Gruppierung (`IMG_…`), danach Rename auf WV-ID
4. Dateinamen/Ableitungen immer von der WV-ID abgeleitet
5. Varianten derselben Arbeit: `{WV-ID}__vN`
6. Jahr, Technik, Video-Links: nur im Work-/Asset-Sidecar (`build_work_sidecars.py`)

## Mac Mini Constraints
- 32 GB Unified Memory → Qwen2.5-VL 7B quantisiert via MLX
- Vision nur auf Preview (~1024–1536 px lange Seite)
- Ableitungen immer vom Master, nicht vom Preview
