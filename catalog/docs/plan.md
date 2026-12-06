# Umsetzungsplan

## Phase M0 — Fundament
Board, Specs, Fixtures. Kein Media-Processing nötig.

## Phase M1 — Ingest + QR
Python-Skripte für Dateiübernahme und QR. Pilot auf `uploads/huemmecke-art/inbox/`.

## Phase M2 — Rotate + OCR-Jahr
EXIF zuerst, dann OCR auf Jahreszahl. Unsicher → Flag statt Rate.

## Phase M3 — Ableitungen
Profile in `config/pipeline.yaml`. Master bleibt unberührt außer Rotation/Farbraum-Normalisierung.

## Phase M4 — Lokale Vision
Preview → Qwen2.5-VL 7B (MLX) → Sidecar mergen. Optional CLIP/Florence später für Smart-Crop.

## Phase M5 — Timelapse
Separate Discovery, dann Keyframe-Reuse der Foto-Pipeline.

## Phase M6 — Betrieb
`catalog run` + Wochenreport. Quarantäne als Review-Inbox.

## Risiken
| Risiko | Mitigation |
|---|---|
| QR schwer lesbar bei Schrägaufnahme | Preprocess + Quarantäne |
| Jahr-OCR trifft Signatur/andere Zahlen | ROI-Heuristik + Review-Flag |
| VLM zu langsam | kleineres Preview, Batch nachts |
| Große Derivate im Git | Datenroot außerhalb Repo |

## Erfolgsmaß
Ein Ordner Rohfotos → Masters + Web + Sidecars + Report, ohne Cursor-Token im Batch.
