# Systemarchitektur — Werkarchiv / Katalog

Interaktive Variante: Cursor-Canvas „Architektur Werkarchiv“ (neben dem Chat).

## Schichten

```text
┌─────────────┐   ┌──────────────────┐   ┌────────────────┐
│  Inbox /    │ → │  Pipeline Mac    │ → │  catalog.json  │
│  Rohmedien  │   │  (Python/MLX)    │   │  + ready/ flat │
└─────────────┘   └──────────────────┘   └───────┬────────┘
                                                 │
                    ┌────────────────────────────┼────────────────┐
                    ▼                            ▼                ▼
             ┌────────────┐              ┌─────────────┐   ┌─────────────┐
             │ Studio UI  │              │ Review UI   │   │ Website /   │
             │ :8787      │              │ :8765       │   │ Artprints   │
             └────────────┘              └─────────────┘   └─────────────┘
```

## Pipeline-Stufen (erweiterbar)

| Stufe | Modul | Pflicht | Notiz |
|---|---|---|---|
| Ingest | `ingest.py` | ja | inbox → work |
| Cluster | `visual_group` + sidecars | ja | ORB/Homographie, kein Histogramm-Merge |
| Vision | `vision_enrich.py` | Mac/MLX | Qwen 3B-4bit Default |
| IDs | `assign_work_ids.py` | ja | `MH-{Jahr}-{UID}` |
| Capture | `media_meta` / ffprobe | ja | EXIF + QuickTime |
| Frontal | `frontal_extract.py` | ja | nur niedriger Skew + Freistellen |
| Ableitungen | T007 | geplant | WebP/Thumb |
| Betrieb | `catalog run` | geplant | Hetzner ohne MLX |

## Datenverträge

- **Eine** Meta-Datei: `$CATALOG_DATA_ROOT/catalog.json`
- Medien flach: `work/ready/{id}.ext`, `__vN`, `.mov`, `__frontal.png`
- Gruppenfotos: eigenes Werk + `also_on[]` auf Einzelwerke
- Design-Tokens Studio: `studio/tokens.css` (an Website angelehnt)

## Erweiterbarkeit

1. Neue Pipeline-Stufe = Script + Ticket + optional Phase in `studio/project/plan.yaml`
2. Neue Studio-Views = Panel in `studio/index.html` + Route in `app.py`
3. Server-Pfad: alles außer MLX-Vision; Vision bleibt Mac oder später CUDA
4. Website konsumiert später Export/Ableitungen, nicht die Roh-Inbox
