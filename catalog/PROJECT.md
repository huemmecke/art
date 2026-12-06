# Catalog Pipeline — Projekt-Home (lokal)

Lokale Katalogisierung von Rohfotos und Timelapses auf dem **Mac Mini (32 GB)**: QR → ID, OCR-Jahr, lokale Vision, Highres/Web-Ableitungen, systematische Sidecars.

**Kein Notion.** Steuerung über `catalog/board/` + `python catalog/scripts/board.py`.

## Outcome
Aus chaotisch fotografierten Arbeiten (mit QR und dezentem Entstehungsjahr) werden reproduzierbare Masters, Web-Varianten und Sidecars für den eigenen Katalog.

## Scope
- In: Fotos (HEIC/JPEG/PNG/RAW), Timelapse-Videos
- Out (zuerst): Website-Publish-Automation, Cloud-Vision als Pflichtpfad
- Zielmaschine: Mac Mini, Python + MLX (Qwen2.5-VL 7B)

## Aktueller Stand
- Milestone **M0** erledigt (Board/Specs/CLI)
- Milestone **M1**: Ingest (**T004**) + IDs ohne QR (**T012**) + visuelle Gruppen/Rename
- Lokale Vision (**T008**): `vision_enrich.py` (Qwen2.5-VL / MLX) → description/keywords
- Auto-IDs `MH-{JAHR}-{UID}` (**assign_work_ids**): Still-EXIF + Video-QuickTime Datum/GPS (**T016**)
- QR (**T005**) später, sobald Codes auf den Arbeiten sind
- Offen: Rotation/OCR-Jahr (**T006**), Ableitungen (**T007**), Video Proxy/Keyframes (**T009**)
- Gruppenfotos: `also_on`-Pointer (**T017**); Pflege in Review-UI
- Frontalbild: `frontal_extract.py` + `presentation.*` (**T018**)
- Review-UI: `review_ui.py` / `Katalog-review.command` (**T019**)
- Ablage **flach**: `work/ready/{id}.ext` (Bilder + MOV + `__frontal`)
- Überblick: `docs/overview.md`

## Schnellstart Mac Mini
```bash
cd /pfad/zu/art
./catalog/scripts/bootstrap_mac.sh --with-model   # Python, ffmpeg, QR, OCR, MLX+Qwen, Ordner
source catalog/.venv/bin/activate
python catalog/scripts/board.py next
```
Stack-Liste: `docs/mac-setup.md`

## Nur Board
```bash
python3 -m pip install -r catalog/requirements.txt
python3 catalog/scripts/board.py milestones
python3 catalog/scripts/board.py next
python3 catalog/scripts/board.py report
```

## Struktur
| Pfad | Rolle |
|---|---|
| `board/milestones.yaml` | Milestones M0–M6 |
| `board/tickets/T*.md` | Tickets inkl. Todos |
| `docs/` | Plan, Specs, Reports |
| `scripts/board.py` | Lokales Ticket-CLI |
| `scripts/bootstrap_mac.sh` | Mac-Install (Brew/venv/MLX) |
| `requirements-mac.txt` | Volle Pipeline-Deps |
| `config/pipeline.yaml` | Pipeline-Defaults |
| `fixtures/` | Beispiel-Sidecars |

## Milestones (Kurz)
1. **M0** Fundament (Board/Specs)
2. **M1** Ingest + QR
3. **M2** Rotation + Jahr-OCR
4. **M3** Ableitungen
5. **M4** Lokale Vision + Sidecars
6. **M5** Timelapse/Video
7. **M6** `catalog run` Betrieb

## Offene Entscheidungen
- Exakte QR-Payload-Konvention (nur ID vs. JSON)
- Web-Format bevorzugt: WebP und/oder JPEG
- Ob XMP + JSON parallel Pflicht bleiben oder JSON canonical ist
