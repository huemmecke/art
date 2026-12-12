# Archive Profile — kontrollierte Konstanten

Pro Werksarchiv eine YAML-Datei unter `config/archives/`.  
Aktuell: [`config/archives/mh.yaml`](../config/archives/mh.yaml) (Martin Hümmecke).

Referenz in `config/pipeline.yaml`:

```yaml
archive_profile: archives/mh.yaml
```

## Idee

Vision schreibt Freitext (`description`, draft-`technique`).  
Kanonische Felder (`object_type`, `materials`, `techniques`, `work_group`) kommen aus dem Archiv-Profil:

```text
Vision-Freitext  →  MH-Term (id)  →  optional AAT-URI
```

## Schema-Pool

| Liste | Quelle |
|---|---|
| `object_types`, `materials` (Kern) | [Linked Art Recommended AAT](https://linked.art/model/vocab/recommended/) |
| MH-Erweiterungen (Acryl, Karton, Collage, Video…) | [Getty AAT](https://vocab.getty.edu/) |
| `work_groups` (`ARTC`, `PRINT`, …) | lokal — [`naming.md`](naming.md) |

## Python

```python
from paths import load_pipeline_config, load_archive_profile, resolve_vocab_term

cfg = load_pipeline_config()
profile = load_archive_profile(cfg)
term = resolve_vocab_term(profile, "materials", "Kraftkarton")
# → {id: cardboard, aat: http://vocab.getty.edu/aat/300014224, …}
```

## Studio UI

Die Detailseite (`/katalog/[id]`) lädt das Profil und bietet Selects für Werkgruppe,
Objekttyp, Technik sowie Checkboxen für Materialien. Gespeichert werden **IDs**
(`catalog.work_group`, `catalog.object_type`, `catalog.materials[]`, `technique.value`).
Unbekannte Vision-Freitexte erscheinen als Option „nicht im Archiv-Profil“.

API: `GET /api/archive-profile`

Noch nicht: automatisches Nachmapping laufender Vision-Läufe (kommt als eigener Schritt).
