"use client";

import { useEffect, useState } from "react";
import { StatusPill } from "@/components/StatusPill";
import type { Plan } from "@/lib/types";

type Report = { name: string; path: string };
type Ticket = { id: string; title: string; status: string; path: string };

export function ProjectBoard({ plan }: { plan: Plan }) {
  const [reports, setReports] = useState<Report[]>([]);
  const [tickets, setTickets] = useState<Ticket[]>([]);

  useEffect(() => {
    fetch("/api/reports")
      .then((r) => r.json())
      .then(setReports)
      .catch(() => setReports([]));
    fetch("/api/tickets")
      .then((r) => r.json())
      .then(setTickets)
      .catch(() => setTickets([]));
  }, []);

  return (
    <>
      <div className="board-section">
        <h2>Nordstern</h2>
        <p>{plan.north_star || ""}</p>
        <p className="motif-meta">Stand {plan.updated || ""}</p>
      </div>

      <div className="board-section">
        <h2>Phasen</h2>
        <div className="lanes">
          {(plan.phases || []).map((p) => (
            <div className="lane" key={p.id}>
              <h3>
                <StatusPill status={p.status} /> {p.id}
              </h3>
              <div className="item">
                <strong>{p.title}</strong>
                <p>{p.goal || ""}</p>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="board-section">
        <h2>Milestones</h2>
        {(plan.milestones || []).map((m) => (
          <div className="item" key={m.id}>
            <div className="id">
              {m.id} · {m.phase || ""}
            </div>
            <p>
              <StatusPill status={m.status} /> {m.title}
            </p>
          </div>
        ))}
      </div>

      <div className="board-section">
        <h2>Testphasen</h2>
        {(plan.test_phases || []).map((t) => (
          <div className="item" key={t.id}>
            <div className="id">{t.id}</div>
            <p>
              <StatusPill status={t.status} /> {t.title}
            </p>
            <ul>
              {(t.checks || []).map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      <div className="board-section">
        <h2>Todos</h2>
        {(plan.todos || []).map((t) => (
          <div className="item" key={t.id}>
            <div className="id">
              {t.id} · {t.phase || ""}
            </div>
            <p>
              <StatusPill status={t.status} /> {t.title}
            </p>
          </div>
        ))}
      </div>

      <div className="board-section">
        <h2>Learnings</h2>
        {(plan.learnings || []).map((l) => (
          <div className="learning" key={l.id}>
            <div className="when">
              {l.date || ""} · {l.id}
            </div>
            <strong>{l.title}</strong>
            <p>{l.text}</p>
          </div>
        ))}
      </div>

      <div className="board-section constants">
        <h2>Konstanten</h2>
        <dl>
          {Object.entries(plan.constants || {}).map(([k, v]) => (
            <div key={k} style={{ display: "contents" }}>
              <dt>{k}</dt>
              <dd>
                <code>{String(v)}</code>
              </dd>
            </div>
          ))}
        </dl>
      </div>

      <div className="board-section">
        <h2>Reports & Tickets</h2>
        <p className="motif-meta">Aus dem Repo (catalog/docs/reports, catalog/board/tickets).</p>
        {reports.map((r) => (
          <div className="item" key={r.path}>
            <div className="id">{r.path}</div>
            <p>
              <a href={`/api/file?path=${encodeURIComponent(r.path)}`} target="_blank" rel="noreferrer">
                {r.name}
              </a>
            </p>
          </div>
        ))}
        {tickets.map((t) => (
          <div className="item" key={t.id}>
            <div className="id">{t.id}</div>
            <p>
              <a href={`/api/file?path=${encodeURIComponent(t.path)}`} target="_blank" rel="noreferrer">
                {t.title || t.id}
              </a>
              {t.status ? (
                <>
                  {" · "}
                  <StatusPill status={t.status} />
                </>
              ) : null}
            </p>
          </div>
        ))}
      </div>
    </>
  );
}
