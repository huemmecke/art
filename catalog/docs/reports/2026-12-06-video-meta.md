# Statusreport — Video Capture-Meta 2026-12-06 (Europe/Berlin)

## Verdict

MOV/MP4 liefern auf dem iPhone brauchbare **Aufnahmezeit + GPS**. Das ist jetzt in der Pipeline verdrahtet und landet in `catalog.json` (`capture.*`), nicht im Dateinamen.

## Erledigt

- `catalog/scripts/media_meta.py`: EXIF (Still) + QuickTime via `ffprobe` (Video)
- `assign_work_ids.py`: Video-only Primary, Jahr aus `creationdate`, `capture.location` + `device`
- `build_work_sidecars.py`: flaches `work/ready/{id}.ext` (Bilder + MOV); alte Unterordner werden geflacht; Reset prüft `work/`-Root
- Spec/Docs: `docs/video-meta.md`, Sidecar-Spec, Architektur-Hinweis
- Board: **T016 done** (Teil von M5); T009 bleibt für Proxy/Keyframes

## Verifiziert an Beispieldatei

`IMG_3736.mov` (iPhone 11 Pro):

| Feld | Wert |
|---|---|
| Aufnahme | 2022-03-15T19:21:38+01:00 (`quicktime`) |
| GPS | 51.5868 N, 8.1867 E (± ~4.7 m) |
| Container `creation_time` | 2026-12-06 — Export, **ignoriert** wenn `creationdate` da |

## Offen

1. T009 Proxy/Poster (Keyframes + Auto-Link Video↔Still erledigt in `video_link.py`)
2. Vision auf Keyframes (nicht auf Roh-MOV) — optional später
3. Manuelles Nachpflegen nur noch für unmatched Videos (`link_videos_needs_review`)

## Milestone-Stand (Ausschnitt)

| MS | Status | Hinweis |
|---|---|---|
| M4 | active | Vision + Auto-IDs für Stills |
| M5 | planned | Meta-Lesen ✓; Normalize/Proxy noch offen |
| M6 | planned | End-to-End Batch |

## Nächster Schritt auf dem Mac Mini

```bash
bash catalog/scripts/sync_scripts_mac.sh
source catalog/config/local-paths.env && source catalog/.venv/bin/activate
python catalog/scripts/assign_work_ids.py   # zieht Capture-Meta nach
# oder voller Reset inkl. Inbox-Videos:
bash catalog/scripts/reset_and_rerun.sh
```
