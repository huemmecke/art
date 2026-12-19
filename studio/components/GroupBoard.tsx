"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { mediaUrl } from "@/lib/media";

type Still = {
  key: string;
  asset_id: string;
  path: string;
  legacy_name: string;
};

type ImageGroup = {
  work_id: string;
  year: string;
  title: string;
  stills: Still[];
};

type VideoItem = {
  key: string;
  original_name: string;
  path: string;
  abs_path: string;
};

type BoardResponse = {
  ok?: boolean;
  error?: string;
  groups?: ImageGroup[];
  videos?: VideoItem[];
  open_count?: number;
  assigned_count?: number;
  video_source?: string | null;
};

function StillThumb({ still }: { still: Still }) {
  const [broken, setBroken] = useState(false);
  if (broken) {
    return (
      <div className="group-video-placeholder">
        <span>?</span>
        <small>{still.legacy_name}</small>
      </div>
    );
  }
  return (
    <img
      loading="lazy"
      decoding="async"
      alt=""
      src={
        still.path.startsWith("/")
          ? mediaUrl(still.path)
          : mediaUrl(still.path, { thumb: true, assetId: still.asset_id })
      }
      onError={() => setBroken(true)}
    />
  );
}

/**
 * Links: unzugewiesene Videos (Originalnamen), Mehrfachauswahl.
 * Rechts: Bildgruppen — Pfeile wechseln die Gruppe.
 * Zuweisen → Video bekommt Asset-Namen der Gruppe und verschwindet links.
 */
export function GroupBoard() {
  const [groups, setGroups] = useState<ImageGroup[]>([]);
  const [videos, setVideos] = useState<VideoItem[]>([]);
  const [openCount, setOpenCount] = useState(0);
  const [assignedCount, setAssignedCount] = useState(0);
  const [videoSource, setVideoSource] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [index, setIndex] = useState(0);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<Set<string>>(() => new Set());
  const [busy, setBusy] = useState(false);

  const reload = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/video-board");
      const data = (await res.json()) as BoardResponse;
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      setGroups(data.groups || []);
      setVideos(data.videos || []);
      setOpenCount(data.open_count ?? (data.videos || []).length);
      setAssignedCount(data.assigned_count ?? 0);
      setVideoSource(data.video_source || null);
      setSelected(new Set());
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const safeIndex = groups.length ? Math.min(index, groups.length - 1) : 0;
  const current = groups[safeIndex] || null;

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const t = e.target as HTMLElement | null;
      if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT")) {
        return;
      }
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        setIndex((i) => Math.max(0, i - 1));
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        setIndex((i) => Math.min(Math.max(groups.length - 1, 0), i + 1));
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [groups.length]);

  const filteredVideos = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return videos;
    return videos.filter((v) => v.original_name.toLowerCase().includes(q));
  }, [videos, query]);

  function toggleSelect(name: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(name)) next.delete(name);
      else next.add(name);
      return next;
    });
  }

  function selectVisible() {
    setSelected(new Set(filteredVideos.map((v) => v.original_name)));
  }

  async function assignSelected() {
    if (!current || !selected.size) return;
    setBusy(true);
    setStatus(null);
    try {
      const res = await fetch("/api/video-assign", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          work_id: current.work_id,
          original_names: [...selected],
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      const names = (data.assigned || [])
        .map((a: { original_name: string; asset_id: string }) => `${a.original_name} → ${a.asset_id}`)
        .join(", ");
      setStatus(`Zugewiesen: ${names}`);
      await reload();
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="group-page">
      <header className="group-header">
        <div>
          <h1 className="group-title">Gruppieren</h1>
          <p className="group-sub">
            Rechts: Bildgruppen. Links: Videos mit Originalnamen — auswählen und der aktiven
            Gruppe zuweisen. Zugewiesene Videos verschwinden links.
          </p>
        </div>
        <div className="group-header-actions">
          <span className="count">
            Videos offen {openCount} · zugewiesen {assignedCount}
          </span>
          <button type="button" className="ghost" onClick={() => void reload()} disabled={loading}>
            Neu laden
          </button>
        </div>
      </header>

      {error ? <p className="group-error">{error}</p> : null}
      {status ? <p className="group-status">{status}</p> : null}
      {!videoSource && !loading ? (
        <p className="group-error">
          Video-Ordner nicht gefunden. Erwartet: Desktop/art/video_mp4 (oder CATALOG_VIDEO_SOURCE).
        </p>
      ) : null}

      <div className="group-nav">
        <button
          type="button"
          className="ghost"
          onClick={() => setIndex((i) => Math.max(0, i - 1))}
          disabled={!groups.length || safeIndex <= 0}
          aria-label="Vorherige Gruppe"
        >
          ←
        </button>
        <span className="count">
          {groups.length ? `${safeIndex + 1} / ${groups.length}` : loading ? "…" : "0"}
              {current
                ? ` · ${current.work_id} · ${current.stills.length} Bild${current.stills.length === 1 ? "" : "er"}`
                : ""}
        </span>
        <button
          type="button"
          className="ghost"
          onClick={() => setIndex((i) => Math.min(groups.length - 1, i + 1))}
          disabled={!groups.length || safeIndex >= groups.length - 1}
          aria-label="Nächste Gruppe"
        >
          →
        </button>
        <button
          type="button"
          onClick={() => void assignSelected()}
          disabled={!current || busy || !selected.size}
        >
          {busy ? "…" : `${selected.size || ""} Video${selected.size === 1 ? "" : "s"} zuweisen`}
        </button>
      </div>

      {loading ? <p className="empty">Lade…</p> : null}

      <div className="group-split">
        <section className="group-pane group-pane-pool" aria-label="Videos">
          <div className="group-pane-head">
            <h2>
              Videos <span className="count">{filteredVideos.length}</span>
            </h2>
            <button type="button" className="ghost" onClick={selectVisible} disabled={!filteredVideos.length}>
              Sichtbare wählen
            </button>
          </div>
          <input
            type="search"
            className="group-pool-search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Originalname suchen…"
            autoComplete="off"
          />
          <div className="group-video-list">
            {filteredVideos.map((video) => {
              const on = selected.has(video.original_name);
              return (
                <label key={video.key} className={`group-video-row${on ? " on" : ""}`}>
                  <input
                    type="checkbox"
                    checked={on}
                    onChange={() => toggleSelect(video.original_name)}
                  />
                  <span className="group-video-preview">
                    <img
                      loading="lazy"
                      alt=""
                      src={`/api/video-poster?name=${encodeURIComponent(video.original_name)}`}
                    />
                  </span>
                  <span className="group-video-name">{video.original_name}</span>
                </label>
              );
            })}
          </div>
          {!loading && !filteredVideos.length ? (
            <p className="empty">Keine offenen Videos.</p>
          ) : null}
        </section>

        <section className="group-pane" aria-label="Bildgruppe">
          <div className="group-pane-head">
            <h2>
              {current ? `Gruppe ${current.work_id}` : "Keine Gruppe"}{" "}
              <span className="count">{current?.stills.length ?? 0}</span>
            </h2>
          </div>
          {current ? (
            <div className="group-tile-grid">
              {current.stills.map((still) => (
                <div key={still.key} className="group-tile">
                  <div className="group-tile-media">
                    <StillThumb still={still} />
                  </div>
                  <div className="group-tile-cap" title={still.path}>
                    <span>{still.legacy_name}</span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="empty">Keine Bildgruppen.</p>
          )}
        </section>
      </div>
    </div>
  );
}
