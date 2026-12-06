# Statusreport — Gruppenfoto relational 2026-12-06 (Europe/Berlin)

## Verdict

Gruppenfoto = **eigene unique ID**. Einzelwerke tragen `also_on: [gruppenfoto_id]` — klassischer Foreign-Key-Pointer, kein Crop-First.

## Modell

```text
Werk → also_on → Gruppenfoto-ID
```

Rückliste am Sheet optional/ableitbar.

## Docs

- `docs/multi-work-photos.md`
- Ticket **T017**
