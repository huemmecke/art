# Report — Studio localhost + Mac-Neustart (2026-12-09)

## Erreicht

- **Studio** als Next.js-App auf `http://127.0.0.1:8787` (Katalog, Meta-Edit, Projektboard).
- Mac läuft mit **echten Daten**: `CATALOG_DATA_ROOT=~/CatalogData/werkarchiv` → Bilder aus `work/ready/`, Meta aus `catalog.json`.
- iCloud-`werkarchiv` oft **ohne** `.git`: Sync über `catalog/scripts/sync_studio_mac.sh` (holt `studio/`, `fonts/`, Root-Launcher).
- Port `8787`: Starter räumt Altprozesse; manuell `kill -9` falls nötig.
- Next `outputFileTracingRoot` = `studio/` (vermeidet falsches `~/package-lock.json`).
- `/api/file` nur noch Markdown unter Reports + Tickets (Publish-Security).
- Apple-Fotos-Export dokumentiert + Skript `export_art_studio_photos.sh` (Album `Art_Studio` → Desktop).

## Layout (Mac)

| Rolle | Pfad |
|---|---|
| Projektroot | `…/iCloud/…/projekte/cursor/werkarchiv` |
| Studio | `…/werkarchiv/studio` |
| Daten | `~/CatalogData/werkarchiv` |
| Ready-Medien | `~/CatalogData/werkarchiv/work/ready/` |
| Branch / PR | `cursor/catalog-pipeline-board-de5c` / [#8](https://github.com/huemmecke/art/pull/8) |

## Neustart Studio

Siehe [mac-quickstart.md](../mac-quickstart.md) und Root-[README.md](../../../README.md).

## Fotos-Export

Siehe [apple-photos-export.md](../apple-photos-export.md):

```bash
bash catalog/scripts/export_art_studio_photos.sh
```

## Weiterarbeit (Agents / Claude)

Offen / sinnvoll als Nächstes:

- Inbox: Export → `~/CatalogData/werkarchiv/inbox/` → Pipeline (`Katalog-starten.command`).
- Smoke T020: Meta-Edit in Studio gegen echte `catalog.json` prüfen.
- Root-`package.json` / `npm run studio` auf dem Mac nachziehen falls noch fehlend (`sync_studio_mac.sh`).
- Frontal / `also_on` Review (P3) fortsetzen.
- Optional: Cursor-Web-App Publish bestätigen (Demo-Fixtures; echte Medien nur lokal auf dem Mac).

Nicht: `git pull` im iCloud-werkarchiv erwarten — dort oft kein Repo.
