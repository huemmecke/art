# Video-Metadaten (MOV/MP4)

QuickTime-Tags aus iPhone-Videos werden in `catalog.json` geschrieben — **nicht** in den Dateinamen.

## Was gelesen wird

| Quelle (`ffprobe` Format-Tags) | Katalogfeld | Hinweis |
|---|---|---|
| `com.apple.quicktime.creationdate` | `capture.datetime`, `creation_year` | Aufnahmezeit inkl. TZ — **bevorzugt** |
| `creation_time` | nur Fallback | oft Export-/Container-Zeit |
| `com.apple.quicktime.location.ISO6709` | `capture.location` | `lat` / `lon` / optional `alt` |
| `…location.accuracy.horizontal` | `capture.location.accuracy_m` | Meter |
| `com.apple.quicktime.make/model` | `capture.device` | z. B. iPhone 11 Pro |

Stills weiter über EXIF (`DateTimeOriginal`, optional GPS).

## Ablage

Ingest legt `.mov` zunächst nach `work/` (wie Fotos).  
`build_work_sidecars.py` legt alles **flach** nach:

```text
work/ready/{work_id}.mov
work/ready/{work_id}.jpg
work/ready/{work_id}__v1.jpg
```

Kein Unterordner pro Werk. Lose `work/*.mov` und alte `ready/{id}/`-Ordner werden eingesammelt.  
`reset_and_rerun.sh` bricht ab, wenn noch Medien im `work/`-Root liegen.

Danach: `assign_work_ids.py` → `MH-{JAHR}-{UID}.mov` (gleiche Syntax).

## Skript

```bash
python catalog/scripts/build_work_sidecars.py   # → ready/{id}/ inkl. Videos
python catalog/scripts/assign_work_ids.py       # QuickTime → Jahr/GPS + MH-ID
```

- Video-only-Werke (Gruppe `TL`) bekommen ebenfalls `MH-{JAHR}-{UID}`.
- Primary = erstes Still, sonst erstes Video.
- `source: quicktime` oder `exif` → hohe Confidence, kein Review-Zwang fürs Jahr.

## Beispiel (`IMG_3736.mov`)

```json
"capture": {
  "datetime": "2022-03-15T19:21:38+01:00",
  "source": "quicktime",
  "location": {
    "lat": 51.5868,
    "lon": 8.1867,
    "alt": 0.0,
    "accuracy_m": 4.748975,
    "iso6709": "+51.5868+008.1867+000.000/",
    "source": "quicktime"
  },
  "device": {
    "make": "Apple",
    "model": "iPhone 11 Pro",
    "software": "15.3.1"
  }
}
```

## Noch offen (M5 / T009)

Proxy, Poster, Keyframes und Auto-Link Video↔Still. Metadaten-Lesen ist erledigt (T016).

Abhängigkeit: `ffmpeg`/`ffprobe` (siehe `docs/mac-setup.md`).
