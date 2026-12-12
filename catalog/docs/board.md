# Lokales Board — Konvention

## Prinzip
Tickets und Milestones liegen als Dateien im Repo. Kein externes Tickettool nötig. Auf dem Mac Mini arbeitest du mit `catalog/scripts/board.py`.

## Milestones
Datei: `board/milestones.yaml`  
Status: `planned | active | done | blocked`

## Tickets
Pfad: `board/tickets/TNNN.md`  
Frontmatter-Felder:

| Feld | Bedeutung |
|---|---|
| `id` | z. B. `T004` |
| `title` | kurze Handlungsbeschreibung |
| `milestone` | `M0`…`M6` |
| `type` | `feature \| spec \| chore \| bug` |
| `status` | `todo \| in_progress \| blocked \| done` |
| `priority` | `P0`…`P3` |
| `assignee` | vorerst `local` |
| `blocked_by` | Liste anderer Ticket-IDs |
| `todos` | Checkliste `{text, done}` |

Body: Kontext + **Done when**.

## CLI
```bash
python3 catalog/scripts/board.py milestones
python3 catalog/scripts/board.py list [--milestone M1] [--status todo]
python3 catalog/scripts/board.py show T004
python3 catalog/scripts/board.py next
python3 catalog/scripts/board.py status T004 in_progress
python3 catalog/scripts/board.py todo-done T001 2
python3 catalog/scripts/board.py report
```

## Workflow
1. `next` lesen
2. Status auf `in_progress`
3. Todos abhaken
4. Bei Done: Status `done`, Report aktualisieren
