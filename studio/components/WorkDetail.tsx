"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { allMembers, isVideoMember, workTechnique, workYear } from "@/lib/catalog-client";
import { mediaUrl } from "@/lib/media";
import type { MediaMember, Work } from "@/lib/types";

function gpsString(loc?: { lat?: number; lon?: number } | null) {
  if (!loc || loc.lat == null || loc.lon == null) return "";
  return `${loc.lat}, ${loc.lon}`;
}

function parseGps(raw: string) {
  if (!raw.trim()) return null;
  const parts = raw.split(/[,\s]+/).filter(Boolean);
  if (parts.length < 2) return null;
  const lat = Number(parts[0]);
  const lon = Number(parts[1]);
  if (Number.isNaN(lat) || Number.isNaN(lon)) return null;
  return { lat, lon };
}

export function WorkDetail({ initial }: { initial: Work }) {
  const [work, setWork] = useState(initial);
  const members = useMemo(() => allMembers(work), [work]);
  const frontalId = work.presentation?.frontal_asset_id;
  const [selected, setSelected] = useState<MediaMember | null>(
    () => members.find((m) => m.asset_id === frontalId) || members[0] || null
  );
  const [flash, setFlash] = useState("");
  const [saving, setSaving] = useState(false);

  const cat = work.catalog || {};
  const cap = work.capture || {};
  const device = cap.device || {};

  const [title, setTitle] = useState(cat.title || "");
  const [year, setYear] = useState(workYear(work));
  const [technique, setTechnique] = useState(workTechnique(work));
  const [workGroup, setWorkGroup] = useState(cat.work_group || "");
  const [desc, setDesc] = useState(cat.description || "");
  const [keywords, setKeywords] = useState((cat.keywords || []).join(", "));
  const [alsoOn, setAlsoOn] = useState((work.also_on || []).join(", "));
  const [frontal, setFrontal] = useState(work.presentation?.frontal_asset_id || "");
  const [notes, setNotes] = useState(work.enrichment?.notes || "");
  const [datetime, setDatetime] = useState(cap.datetime || "");
  const [gps, setGps] = useState(gpsString(cap.location));
  const [camera, setCamera] = useState([device.make, device.model].filter(Boolean).join(" "));

  function showFlash(msg: string) {
    setFlash(msg);
    window.setTimeout(() => setFlash(""), 2200);
  }

  function syncForm(next: Work) {
    setWork(next);
    const c = next.catalog || {};
    const capture = next.capture || {};
    const d = capture.device || {};
    setTitle(c.title || "");
    setYear(workYear(next));
    setTechnique(workTechnique(next));
    setWorkGroup(c.work_group || "");
    setDesc(c.description || "");
    setKeywords((c.keywords || []).join(", "));
    setAlsoOn((next.also_on || []).join(", "));
    setFrontal(next.presentation?.frontal_asset_id || "");
    setNotes(next.enrichment?.notes || "");
    setDatetime(capture.datetime || "");
    setGps(gpsString(capture.location));
    setCamera([d.make, d.model].filter(Boolean).join(" "));
  }

  async function save(extra: Record<string, unknown> = {}) {
    setSaving(true);
    try {
      const payload = {
        work_id: work.work_id,
        title: title.trim(),
        description: desc,
        keywords: keywords
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        also_on: alsoOn
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        work_group: workGroup.trim(),
        year: year.trim(),
        technique: technique.trim(),
        notes,
        frontal_asset_id: frontal.trim() || null,
        capture: {
          datetime: datetime.trim() || null,
          location: parseGps(gps),
          device_text: camera.trim() || null,
        },
        ...extra,
      };
      const res = await fetch("/api/work", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || res.statusText);
      syncForm(data.work);
      showFlash("Gespeichert");
    } catch (err) {
      showFlash(`Fehler: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setSaving(false);
    }
  }

  const exif = {
    asset_id: selected?.asset_id,
    path: selected?.path,
    role: selected?.role,
    variant_index: selected?.variant_index,
    legacy_name: selected?.legacy_name,
    capture_datetime: cap.datetime,
    capture_source: cap.source,
    location: cap.location,
    device,
    presentation: work.presentation || {},
    creation_year: work.creation_year || {},
    technique: work.technique || {},
  };

  return (
    <>
      <div className="back">
        <Link href="/katalog" className="ghost" style={{ display: "inline-block", padding: "0.45rem 0.85rem", border: "1px solid var(--studio-hairline-strong)", borderRadius: "var(--studio-radius)" }}>
          ← alle Motive
        </Link>
      </div>
      <h1 style={{ margin: "0 0 1rem", fontSize: "1.4rem", fontWeight: 500, letterSpacing: "-0.02em" }}>
        {work.work_id} — {title || "ohne Titel"}
      </h1>
      <div className="detail-layout">
        <div>
          <div className="media-strip">
            {members.length ? (
              members.map((m) => {
                const sel = selected?.asset_id === m.asset_id;
                const isFrontal = m.asset_id === work.presentation?.frontal_asset_id || m.role === "frontal";
                const url = mediaUrl(m.path);
                return (
                  <button
                    key={m.asset_id}
                    type="button"
                    className={`media-card ${sel ? "selected" : ""}`}
                    onClick={() => setSelected(m)}
                  >
                    <div className="preview">
                      {isVideoMember(m) ? (
                        <video muted preload="metadata" src={`${url}#t=0.1`} />
                      ) : (
                        <img loading="lazy" alt="" src={url} />
                      )}
                    </div>
                    <div className="file">
                      {m.asset_id}
                      {isFrontal ? " · frontal" : ""}
                      <br />
                      {m.role || ""}
                    </div>
                  </button>
                );
              })
            ) : (
              <p className="empty">Keine Medien</p>
            )}
          </div>
          <p className="motif-meta">
            Medium wählen für EXIF/Capture. Frontal-Asset-ID setzen oder Button nutzen.
          </p>
        </div>

        <div className="editor">
          <h2>Metadaten</h2>
          <div className="field">
            <label>Work-ID</label>
            <input value={work.work_id} readOnly />
          </div>
          <div className="field-row">
            <div className="field">
              <label>Titel</label>
              <input value={title} onChange={(e) => setTitle(e.target.value)} />
            </div>
            <div className="field">
              <label>Jahr</label>
              <input value={year} onChange={(e) => setYear(e.target.value)} />
            </div>
          </div>
          <div className="field-row">
            <div className="field">
              <label>Technik</label>
              <input value={technique} onChange={(e) => setTechnique(e.target.value)} />
            </div>
            <div className="field">
              <label>Work-Group</label>
              <input value={workGroup} onChange={(e) => setWorkGroup(e.target.value)} />
            </div>
          </div>
          <div className="field">
            <label>Beschreibung</label>
            <textarea value={desc} onChange={(e) => setDesc(e.target.value)} />
          </div>
          <div className="field">
            <label>Keywords (Komma)</label>
            <input value={keywords} onChange={(e) => setKeywords(e.target.value)} />
          </div>
          <div className="field">
            <label>also_on (Gruppenfoto-IDs, Komma)</label>
            <input value={alsoOn} onChange={(e) => setAlsoOn(e.target.value)} />
          </div>
          <div className="field">
            <label>Frontal Asset-ID</label>
            <input value={frontal} onChange={(e) => setFrontal(e.target.value)} />
          </div>
          <div className="field">
            <label>Notizen</label>
            <textarea value={notes} onChange={(e) => setNotes(e.target.value)} />
          </div>

          <div className="exif-block">
            <h2 style={{ fontSize: "1rem" }}>Gewähltes Medium</h2>
            <div className="field">
              <label>Datei / Asset</label>
              <input
                readOnly
                value={selected ? `${selected.asset_id} · ${selected.path || ""}` : ""}
              />
            </div>
            <div className="field-row">
              <div className="field">
                <label>Aufnahmezeit (editierbar)</label>
                <input value={datetime} onChange={(e) => setDatetime(e.target.value)} />
              </div>
              <div className="field">
                <label>Gerät</label>
                <input value={camera} onChange={(e) => setCamera(e.target.value)} />
              </div>
            </div>
            <div className="field">
              <label>GPS lat, lon</label>
              <input
                value={gps}
                onChange={(e) => setGps(e.target.value)}
                placeholder="51.58, 8.18"
              />
            </div>
            <label
              style={{
                fontSize: "0.72rem",
                color: "var(--studio-ink-soft)",
                textTransform: "uppercase",
                letterSpacing: "0.06em",
              }}
            >
              Roh-Meta / EXIF
            </label>
            <pre>{JSON.stringify(exif, null, 2)}</pre>
          </div>

          <div style={{ display: "flex", gap: "0.5rem", marginTop: "1rem", flexWrap: "wrap" }}>
            <button type="button" className="primary" disabled={saving} onClick={() => save()}>
              Speichern
            </button>
            <button
              type="button"
              disabled={saving || !selected}
              onClick={() => {
                if (!selected) return;
                setFrontal(selected.asset_id);
                save({ set_frontal: selected.asset_id });
              }}
            >
              Gewähltes Medium = Frontal
            </button>
          </div>
        </div>
      </div>
      <div className={`flash ${flash ? "show" : ""}`} role="status">
        {flash}
      </div>
    </>
  );
}
