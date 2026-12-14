# Report — Pipeline- & Studio-Laufzeiten (Mac Mini, 2026-12-12 … 14)

Quellen: Terminal-Logs auf dem Mac Mini (`ttys003` / `ttys004`). Zeiten Europe/Berlin.  
Vor diesem Report gab es **keine** automatische Gesamtlaufzeit — nur `reports/vision_*.json` und Manifeste.

## Lauf A — voller Reset (`reset_and_rerun.sh`)

| | |
|---|---|
| Start | Sa 12. Dez 2026 ~11:48 |
| Ende | So 13. Dez 2026 ~04:10 (`catalog.json` mtime) |
| Dauer | **~16 h 22 min** |
| Inbox | 2829 Medien |
| Ergebnis | 1715 Werke, 2829 Assets, 514 mit Beschreibung |
| Ready | 2898 Dateien |

Grobe Phasen (aus Log-Markern):

| Phase | Dauer (ca.) |
|---|---|
| Ingest | ~30 min (Manifest `ingest_20261212_121909_…`) |
| Sidecars / Clustering | kurz im Vergleich |
| Vision (Qwen2.5-VL-3B) | ~15 h (514 Stills) |
| Assign IDs + Frontal | ~30–45 min |

## Lauf B — Video-Link-Rebuild (`build_work_sidecars.py`)

Nach Sync der Video-Link-Scripts (Stem + Keyframes/ORB), **ohne** Reset/Vision:

| | |
|---|---|
| Start | So 13. Dez 2026 ~10:46 |
| Ende | Mo 14. Dez 2026 ~18:21 |
| Dauer | **~31 h 35 min** |
| Input | 2898 Medien (1697 Stills, 1201 Videos) |
| Ergebnis | 1519 Werke, 2898 Assets (Videos in Still-Cluster gemerged) |

## Lauf C — Studio Next.js Cold-Start (echter Katalog)

Pfad: iCloud `…/werkarchiv/studio` · Data: `~/CatalogData/werkarchiv` · `npm run studio` → :8787

| Marker | Dauer |
|---|---|
| `✓ Ready in …` (Dev-Server Boot) | **1504,3 s** (~25 min) |
| `✓ Compiled /katalog` (erste Route) | **292 s** (632 Modules) |
| `GET /` 307 | **349 692 ms** (~5,8 min) |
| `GET /katalog` 200 (1. Request) | **330 489 ms** (~5,5 min) |
| `GET /katalog` 200 (2. Request, warm) | **2139 ms** |
| `✓ Compiled /api/media` | **2,5 s** (649 Modules) |

### Was Next hier genau macht

1. **Ready (~25 min):** `next dev` startet, lädt Config, baut den Compiler, scannt `node_modules` + App-Tree. Noch kein Seiteninhalt.
2. **Compiled /katalog (~5 min):** Erster Treffer auf `/katalog` → On-Demand-Compile der Seite + Abhängigkeiten (~632 Module) in Dev.
3. **GET /katalog (kalt ~5,5 min):** Compile + Server-Render: liest die ganze `catalog.json` (~3,5 MB), übergibt **alle ~1500 Werke** an die Client-Grid-Komponente (großes RSC-/Props-Paket).
4. **Warm (~2 s):** Compile-Cache da → nur noch JSON lesen + Render; deshalb viel schneller.
5. **`/api/media`:** Separater API-Route-Compile; liefert danach Dateien aus `work/ready/`.

### Warum so lange (Ursachen)

- **Studio unter iCloud Drive** (`Mobile Documents/…`): tausende kleine Dateien in `node_modules` → sehr langsames Lesen/Watching beim Cold-Start.
- **Dev-Mode On-Demand-Compile:** erster Besuch jeder Route kompiliert live; Production-`next build` wäre anders.
- **Großer Katalog-SSR:** erste `/katalog`-Antwort serialisiert den kompletten Works-Array (~1500 Einträge), nicht nur eine Seite.
- **Nicht** die Vision-Pipeline und **nicht** erneutes Scannen aller Bilder — nur Next + einmal `catalog.json`.

Praktisch: Server nach `Ready` **nicht** killen; zweiten Seitenaufruf abwarten (~2 s). Dauerhaft schneller: `studio/` lokal außerhalb iCloud (z. B. `~/dev/werkarchiv/studio`) und nur syncen.

## Bewertung / Baseline

- Vision dominiert den vollen Reset (~15 h / 514 Werke ≈ ~1,7 min/Werk).
- Video-Link (Keyframes + ORB gegen alle Cluster) war bei ~1200 Videos deutlich teurer als der Sidecar-Bau ohne Vision.
- Studio-Cold-Start (~25 min Ready) ist iCloud/Dev-Overhead; warmes `/katalog` ist akzeptabel (~2 s).
- Nächste Pipeline-Läufe schreiben automatisch nach `$CATALOG_DATA_ROOT/reports/pipeline_runs/` (siehe `reset_and_rerun.sh`).

## Folge

- Ticket-Bezug: T010 (Laufstatistik / Wochenreport) — hier Timing-Baseline, noch kein voller Wochenreport.
- Optional später: Katalog-Grid paginieren / leichter Payload; Studio außerhalb iCloud starten.
