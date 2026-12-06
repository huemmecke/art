# Gruppenfotos — relationaler Pointer

## In einfachen Worten

1. Das **Gruppenfoto** bekommt wie jedes andere Medium eine **eigene unique ID** (z. B. `MH-2022-…`).
2. Die **Einzelwerke** behalten ihre eigenen IDs und Fotos.
3. Am Einzelwerk steht nur ein **Verweis** auf die Gruppenfoto-ID — klassisch relational (Foreign Key).

Kein Ausschneiden. Kein „ein Foto = viele Werke in einer ID“.

## Relation

```text
Werk A  ──also_on──►  Gruppenfoto G
Werk B  ──also_on──►  Gruppenfoto G
Werk C  ──also_on──►  Gruppenfoto G

G hat eigene work_id, eigene Datei unter work/ready/{G}/
```

Die Rückrichtung (`shows_works` am Gruppenfoto) ist **optional / ableitbar** (Werke suchen, die auf `G` zeigen). Primär und kanonisch ist der Pointer **am Werk**.

## Katalog-Felder

**Gruppenfoto** (eigene Zeile / eigenes Werk):

```json
{
  "work_id": "MH-2022-SHEET01",
  "catalog": {
    "work_group": "SHEET",
    "title": "",
    "language": "de"
  },
  "members": {
    "stills": [
      {
        "asset_id": "MH-2022-SHEET01",
        "path": "work/ready/MH-2022-SHEET01/MH-2022-SHEET01.jpg",
        "role": "sheet"
      }
    ],
    "framed": [],
    "videos": []
  },
  "enrichment": {
    "multi_work": true,
    "notes": "Gruppenfoto — wird von anderen Werken referenziert"
  }
}
```

**Einzelwerk** (Pointer auf die Gruppenfoto-ID):

```json
{
  "work_id": "MH-2022-A1B2C3D4",
  "also_on": ["MH-2022-SHEET01"],
  "members": { "stills": ["…"], "framed": [], "videos": [] }
}
```

`also_on`: Liste von `work_id`s der Gruppenfotos (meist eines).  
Mehrere Gruppenfotos möglich, falls dasselbe Werk auf mehreren Übersichtsfotos vorkommt.

## Regeln

- Jede ID unique im Künstler-Namensraum `MH` (wie immer).
- Dateiname = ID; Meta nur in `catalog.json`.
- ORB/Gruppierung: Gruppenfotos (`work_group: SHEET` / `multi_work`) nicht mit Einzelwerken zu einer ID mergen.
- Vision: am Einzelwerk die Einzelaufnahme; am Sheet optional eigene kurze Notiz.

## Ticket

**T017** — Pointer `also_on` pflegen; Sheet-Einträge mit eigener ID.
