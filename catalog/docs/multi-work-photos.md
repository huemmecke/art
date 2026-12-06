# Gruppenfotos mit mehreren Werken

Manchmal liegt mehr als eine Zeichnung auf demselben Foto.  
Wir **schneiden nichts aus**. Jedes Werk behält seine eigenen Fotos; das Gruppenfoto ist nur ein **Verweis**.

## In einfachen Worten

- Werk A hat seine normalen Fotos.
- Es gibt zusätzlich ein Gruppenfoto (mehrere Zeichnungen darauf).
- Am Werk steht ein **Pointer**: „kommt auch vor auf Gruppenfoto X“.
- Am Gruppenfoto steht die Liste: „zeigt Werke A, B, C“.

So weiß man später: Einzelaufnahme und Gruppenfoto gehören zusammen — ohne doppelte Katalogeinträge aus Crops.

## Katalog-Modell

Am **Werk** (Pointer hinaus):

```json
{
  "work_id": "MH-2022-A1B2C3D4",
  "members": { "stills": [ "…" ], "videos": [] },
  "also_on": [
    {
      "sheet_work_id": "IMG_1200",
      "sheet_path": "work/ready/IMG_1200/IMG_1200.jpg",
      "note": "Gruppenfoto Tisch"
    }
  ]
}
```

Am **Gruppenfoto** (Pointer hinein):

```json
{
  "work_id": "IMG_1200",
  "catalog": { "work_group": "SHEET", "title": "" },
  "members": {
    "stills": [
      {
        "asset_id": "IMG_1200",
        "path": "work/ready/IMG_1200/IMG_1200.jpg",
        "role": "sheet"
      }
    ]
  },
  "shows_works": ["MH-2022-A1B2C3D4", "MH-2022-E5F6G7H8"],
  "enrichment": {
    "multi_work": true,
    "multi_work_needs_review": true,
    "notes": "Gruppenfoto — shows_works nachpflegen"
  }
}
```

Optional später: grobe Region auf dem Sheet (`x,y,w,h`), wenn man markieren will *wo* das Werk liegt — kein Pflicht-Crop.

## Was wir nicht tun

- Kein automatisches Ausschneiden als eigene Master-Dateien
- Kein Mergen aller Motive zu einer `work_id`
- Kein ORB-Merge Sheet ↔ Einzelwerk nur wegen ähnlichem Hintergrund

## Operativ (jetzt)

1. Gruppenfoto normal ingestieren (eigener Katalog-Eintrag, Flag `multi_work`).
2. In `shows_works` / `also_on` die Werk-IDs eintragen (manuell oder später UI).
3. Einzelwerke weiter über ihre eigenen Stills beschreiben (Vision).

Ticket: **T017**.
