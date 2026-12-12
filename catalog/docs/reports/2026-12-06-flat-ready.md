# Statusreport — Flat ready/ 2026-12-06 (Europe/Berlin)

## Verdict

**Ein Ordner pro Werk entfällt.** Alles umbenannt flach unter `work/ready/`:

```text
work/ready/MH-2022-….jpg
work/ready/MH-2022-…__v1.jpg
work/ready/MH-2022-….mov
```

ID steckt im Dateinamen; Gruppen gehören in `catalog.json`, nicht in Unterordner.

## Warum

- Einfacher Finder/Batch
- Bilder und MOVs gleiche Syntax
- Keine leeren/halb gefüllten Werk-Ordner; keine Orphans neben `ready/{id}/`

## Migration

`build_work_sidecars.py` flacht bestehende `ready/{id}/`-Unterordner und sweept lose `work/*` Medien.
