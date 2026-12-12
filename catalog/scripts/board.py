#!/usr/bin/env python3
"""Lokales Ticket-Board für die Katalog-Pipeline (ohne Notion/Cloud)."""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "board"
TICKETS = BOARD / "tickets"
MILESTONES = BOARD / "milestones.yaml"

FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.DOTALL)


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def require_yaml() -> None:
    if yaml is None:
        die("PyYAML fehlt. Installieren: pip install pyyaml")


def load_milestones() -> dict:
    require_yaml()
    with MILESTONES.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def parse_ticket(path: Path) -> dict:
    require_yaml()
    text = path.read_text(encoding="utf-8")
    m = FRONTMATTER_RE.match(text)
    if not m:
        die(f"Kein YAML-Frontmatter in {path.name}")
    meta = yaml.safe_load(m.group(1)) or {}
    meta["_path"] = path
    meta["_body"] = m.group(2).strip()
    meta["id"] = meta.get("id") or path.stem
    return meta


def iter_tickets() -> list[dict]:
    if not TICKETS.exists():
        return []
    tickets = [parse_ticket(p) for p in sorted(TICKETS.glob("T*.md"))]
    return tickets


def write_ticket(meta: dict, body: str) -> None:
    require_yaml()
    path: Path = meta.pop("_path")
    meta.pop("_body", None)
    # Stable key order for readability
    order = [
        "id",
        "title",
        "milestone",
        "type",
        "status",
        "priority",
        "assignee",
        "created",
        "updated",
        "blocked_by",
        "todos",
    ]
    ordered = {k: meta[k] for k in order if k in meta}
    for k, v in meta.items():
        if k not in ordered:
            ordered[k] = v
    fm = yaml.safe_dump(ordered, allow_unicode=True, sort_keys=False).strip()
    path.write_text(f"---\n{fm}\n---\n\n{body.rstrip()}\n", encoding="utf-8")


def cmd_milestones(_: argparse.Namespace) -> None:
    data = load_milestones()
    print(f"Project: {data.get('project')}")
    print(f"Updated: {data.get('updated')}\n")
    for m in data.get("milestones", []):
        print(f"{m['id']:3}  {m['status']:8}  {m['title']}")
        print(f"     {m['goal']}")
        print()


def cmd_list(args: argparse.Namespace) -> None:
    tickets = iter_tickets()
    if args.milestone:
        tickets = [t for t in tickets if t.get("milestone") == args.milestone]
    if args.status:
        tickets = [t for t in tickets if t.get("status") == args.status]
    if not tickets:
        print("Keine Tickets.")
        return
    for t in tickets:
        todos = t.get("todos") or []
        open_todos = sum(1 for x in todos if not x.get("done"))
        print(
            f"{t['id']:8}  {t.get('status', '?'):10}  "
            f"{t.get('milestone', '-') :3}  {t.get('priority', '-'):6}  "
            f"{t.get('title')}  (open todos: {open_todos})"
        )


def cmd_show(args: argparse.Namespace) -> None:
    ticket_id = args.id.upper()
    matches = [t for t in iter_tickets() if t["id"].upper() == ticket_id]
    if not matches:
        die(f"Ticket nicht gefunden: {args.id}")
    t = matches[0]
    print(f"# {t['id']} — {t.get('title')}")
    print(f"status: {t.get('status')} | milestone: {t.get('milestone')} | priority: {t.get('priority')}")
    print()
    todos = t.get("todos") or []
    if todos:
        print("Todos:")
        for i, item in enumerate(todos, 1):
            mark = "x" if item.get("done") else " "
            print(f"  [{mark}] {i}. {item.get('text')}")
        print()
    print(t.get("_body") or "")


def cmd_next(_: argparse.Namespace) -> None:
    order = {"in_progress": 0, "todo": 1, "blocked": 2, "done": 9}
    prio = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    tickets = [
        t
        for t in iter_tickets()
        if t.get("status") in {"todo", "in_progress"}
    ]
    tickets.sort(
        key=lambda t: (
            order.get(t.get("status", "todo"), 5),
            prio.get(t.get("priority", "P2"), 5),
            t.get("id", ""),
        )
    )
    if not tickets:
        print("Nichts Offenes.")
        return
    t = tickets[0]
    print(f"Next: {t['id']} — {t.get('title')} [{t.get('status')}/{t.get('priority')}]")
    open_todos = [x for x in (t.get("todos") or []) if not x.get("done")]
    if open_todos:
        print(f"  → {open_todos[0].get('text')}")


def cmd_status(args: argparse.Namespace) -> None:
    ticket_id = args.id.upper()
    matches = [t for t in iter_tickets() if t["id"].upper() == ticket_id]
    if not matches:
        die(f"Ticket nicht gefunden: {args.id}")
    t = matches[0]
    body = t.get("_body") or ""
    t["status"] = args.status
    t["updated"] = dt.date.today().isoformat()
    write_ticket(t, body)
    print(f"{t['id']} → {args.status}")


def cmd_todo_done(args: argparse.Namespace) -> None:
    ticket_id = args.id.upper()
    matches = [t for t in iter_tickets() if t["id"].upper() == ticket_id]
    if not matches:
        die(f"Ticket nicht gefunden: {args.id}")
    t = matches[0]
    todos = t.get("todos") or []
    idx = args.n - 1
    if idx < 0 or idx >= len(todos):
        die(f"Todo-Index außerhalb: {args.n}")
    todos[idx]["done"] = True
    t["todos"] = todos
    t["updated"] = dt.date.today().isoformat()
    body = t.get("_body") or ""
    write_ticket(t, body)
    print(f"{t['id']} todo #{args.n} erledigt: {todos[idx].get('text')}")


def cmd_report(_: argparse.Namespace) -> None:
    data = load_milestones()
    tickets = iter_tickets()
    by_status: dict[str, int] = {}
    by_ms: dict[str, dict[str, int]] = {}
    for t in tickets:
        st = t.get("status", "unknown")
        by_status[st] = by_status.get(st, 0) + 1
        ms = t.get("milestone", "?")
        by_ms.setdefault(ms, {})
        by_ms[ms][st] = by_ms[ms].get(st, 0) + 1

    print(f"# Statusreport {dt.date.today().isoformat()}")
    print(f"Project: {data.get('project')}\n")
    print("## Tickets gesamt")
    for st, n in sorted(by_status.items()):
        print(f"- {st}: {n}")
    print("\n## Pro Milestone")
    for m in data.get("milestones", []):
        mid = m["id"]
        stats = by_ms.get(mid, {})
        total = sum(stats.values())
        done = stats.get("done", 0)
        print(f"- {mid} {m['title']} [{m['status']}] — {done}/{total} done")
    open_tickets = [t for t in tickets if t.get("status") != "done"]
    print("\n## Offen")
    for t in open_tickets:
        print(f"- {t['id']}: {t.get('title')} ({t.get('status')})")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Lokales Katalog-Board")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("milestones", help="Milestones anzeigen").set_defaults(func=cmd_milestones)

    list_p = sub.add_parser("list", help="Tickets listen")
    list_p.add_argument("--milestone", "-m")
    list_p.add_argument("--status", "-s")
    list_p.set_defaults(func=cmd_list)

    show_p = sub.add_parser("show", help="Ticket anzeigen")
    show_p.add_argument("id")
    show_p.set_defaults(func=cmd_show)

    sub.add_parser("next", help="Nächstes Ticket").set_defaults(func=cmd_next)

    st = sub.add_parser("status", help="Ticket-Status setzen")
    st.add_argument("id")
    st.add_argument("status", choices=["todo", "in_progress", "blocked", "done"])
    st.set_defaults(func=cmd_status)

    td = sub.add_parser("todo-done", help="Todo in Ticket abhaken")
    td.add_argument("id")
    td.add_argument("n", type=int, help="1-basierter Todo-Index")
    td.set_defaults(func=cmd_todo_done)

    sub.add_parser("report", help="Kurzreport ausgeben").set_defaults(func=cmd_report)
    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
