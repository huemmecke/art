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
  assigned_work_id: string | null;
};

type ImageItem = {
  key: string;
  original_name: string;
  path: string;
  asset_id: string;
  assigned_group_id: string | null;
};

type BoardResponse = {
  ok?: boolean;
  error?: string;
  groups?: ImageGroup[];
  videos?: VideoItem[];
  images?: ImageItem[];
  video_source?: string | null;
};

function mediaSrc(filePath: string, assetId?: string) {
  if (filePath.startsWith("/")) return mediaUrl(filePath);
  return mediaUrl(filePath, { thumb: true, assetId });
}

function StillThumb({ path, name, assetId }: { path: string; name: string; assetId?: string }) {
  const [broken, setBroken] = useState(false);
  if (broken) {
    return (
      <div className="group-video-placeholder">
        <span>?</span>
        <small>{name}</small>
      </div>
    );
  }
  return (
    <img
      loading="lazy"
      decoding="async"
      alt=""
      src={mediaSrc(path, assetId)}
      onError={() => setBroken(true)}
    />
  );
}

export function GroupBoard() {
  const [groups, setGroups] = useState<ImageGroup[]>([]);
  const [videos, setVideos] = useState<VideoItem[]>([]);
  const [images, setImages] = useState<ImageItem[]>([]);
  const [videoSource, setVideoSource] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [index, setIndex] = useState(0);
  const [activeGroupId, setActiveGroupId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [pool, setPool] = useState<"videos" | "images">("videos");
  const [showOpen, setShowOpen] = useState(true);
  const [showAssigned, setShowAssigned] = useState(false);
  const [selected, setSelected] = useState<Set<string>>(() => new Set());
  const [busy, setBusy] = useState(false);

  const reload = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/video-board");
      const data = (await res.json()) as BoardResponse;
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      const nextGroups = data.groups || [];
      setGroups(nextGroups);
      setVideos(data.videos || []);
      setImages(data.images || []);
      setActiveGroupId((prev) => {
        if (prev && nextGroups.some((g) => g.work_id === prev)) return prev;
        return nextGroups[0]?.work_id || null;
      });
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

  const safeIndex = (() => {
    if (!groups.length) return 0;
    if (activeGroupId) {
      const found = groups.findIndex((g) => g.work_id === activeGroupId);
      if (found >= 0) return found;
    }
    return Math.min(index, groups.length - 1);
  })();
  const current = groups[safeIndex] || null;

  function goTo(nextIndex: number) {
    if (!groups.length) return;
    const i = Math.max(0, Math.min(groups.length - 1, nextIndex));
    setIndex(i);
    setActiveGroupId(groups[i]?.work_id || null);
  }

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const t = e.target as HTMLElement | null;
      if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT")) {
        return;
      }
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        goTo(safeIndex - 1);
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        goTo(safeIndex + 1);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [groups.length, safeIndex]);

  const filteredVideos = useMemo(() => {
    const q = query.trim().toLowerCase();
    return videos.filter((v) => {
      const assigned = Boolean(v.assigned_work_id);
      if (assigned && !showAssigned) return false;
      if (!assigned && !showOpen) return false;
      if (q && !v.original_name.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [videos, query, showAssigned, showOpen]);

  const filteredImages = useMemo(() => {
    const q = query.trim().toLowerCase();
    return images.filter((img) => {
      const assigned = Boolean(img.assigned_group_id);
      if (assigned && !showAssigned) return false;
      if (!assigned && !showOpen) return false;
      if (q && !img.original_name.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [images, query, showAssigned, showOpen]);

  function toggleSelect(name: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(name)) next.delete(name);
      else next.add(name);
      return next;
    });
  }

  function selectVisible() {
    if (pool === "videos") {
      setSelected(new Set(filteredVideos.filter((v) => !v.assigned_work_id).map((v) => v.original_name)));
    } else {
      setSelected(new Set(filteredImages.filter((i) => !i.assigned_group_id).map((i) => i.original_name)));
    }
  }

  async function assignSelected() {
    if (!current || !selected.size) return;
    setBusy(true);
    setStatus(null);
    try {
      if (pool === "videos") {
        const open = [...selected].filter((n) => !videos.find((v) => v.original_name === n)?.assigned_work_id);
        const res = await fetch("/api/video-assign", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ work_id: current.work_id, original_names: open }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
        setStatus(`${open.length} Video(s) → ${current.work_id}`);
      } else {
        const res = await fetch("/api/image-group", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ original_names: [...selected], group_id: current.work_id }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
        setStatus(`${selected.size} Bild(er) → ${current.work_id}`);
      }
      await reload();
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function removeImage(name: string) {
    setBusy(true);
    setStatus(null);
    try {
      const res = await fetch("/api/image-group", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ original_names: [name], group_id: null }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      setStatus(`${name} aus der Gruppe genommen`);
      await reload();
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const poolCount = pool === "videos" ? filteredVideos.length : filteredImages.length;

  return (
    <div className="group-page">
      <header className="group-header">
        <div>
          <h1 className="group-title">Gruppieren</h1>
          <p className="group-sub">
            Rechts die Bildgruppe. Links Videos oder Bilder wählen und zuweisen. Haken rechts nimmt
            ein Bild aus der Gruppe.
          </p>
        </div>
        <div className="group-header-actions">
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
          onClick={() => goTo(safeIndex - 1)}
          disabled={!groups.length || safeIndex <= 0}
          aria-label="Vorherige Gruppe"
        >
          ←
        </button>
        <span className="count">
          {groups.length ? `${safeIndex + 1} / ${groups.length}` : loading ? "…" : "0"}
          {current ? ` · ${current.work_id} · ${current.stills.length} Bilder` : ""}
        </span>
        <button
          type="button"
          className="ghost"
          onClick={() => goTo(safeIndex + 1)}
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
          {busy ? "…" : `${selected.size || ""} zuweisen`}
        </button>
      </div>

      {loading ? <p className="empty">Lade…</p> : null}

      <div className="group-split">
        <section className="group-pane group-pane-pool" aria-label="Pool">
          <div className="group-pane-head">
            <div className="group-pool-tabs">
              <button
                type="button"
                className={pool === "videos" ? undefined : "ghost"}
                onClick={() => {
                  setPool("videos");
                  setSelected(new Set());
                }}
              >
                Videos
              </button>
              <button
                type="button"
                className={pool === "images" ? undefined : "ghost"}
                onClick={() => {
                  setPool("images");
                  setSelected(new Set());
                }}
              >
                Bilder
              </button>
            </div>
            <span className="count">{poolCount}</span>
          </div>
          <div className="group-pool-filters">
            <label>
              <input
                type="checkbox"
                checked={showOpen}
                onChange={(e) => setShowOpen(e.target.checked)}
              />
              nicht zugewiesen
            </label>
            <label>
              <input
                type="checkbox"
                checked={showAssigned}
                onChange={(e) => setShowAssigned(e.target.checked)}
              />
              zugewiesen
            </label>
            <button type="button" className="ghost" onClick={selectVisible} disabled={!poolCount}>
              Offene wählen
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

          {pool === "videos" ? (
            <div className="group-video-grid">
              {filteredVideos.map((video) => {
                const on = selected.has(video.original_name);
                const assigned = Boolean(video.assigned_work_id);
                return (
                  <button
                    key={video.key}
                    type="button"
                    className={`group-video-tile${on ? " on" : ""}${assigned ? " assigned" : ""}`}
                    disabled={assigned}
                    title={video.original_name}
                    onClick={() => toggleSelect(video.original_name)}
                  >
                    <img
                      loading="lazy"
                      alt=""
                      src={`/api/video-poster?name=${encodeURIComponent(video.original_name)}`}
                    />
                    {on ? <span className="group-video-check">✓</span> : null}
                  </button>
                );
              })}
            </div>
          ) : (
            <div className="group-tile-grid group-tile-grid-pool">
              {filteredImages.map((img) => {
                const on = selected.has(img.original_name);
                const assigned = Boolean(img.assigned_group_id);
                return (
                  <button
                    key={img.key}
                    type="button"
                    className={`group-tile group-tile-add${on ? " is-primary" : ""}${assigned ? " is-assigned" : ""}`}
                    onClick={() => {
                      if (!assigned) toggleSelect(img.original_name);
                    }}
                    disabled={assigned}
                    title={img.original_name}
                  >
                    <div className="group-tile-media">
                      <StillThumb path={img.path} name={img.original_name} assetId={img.asset_id} />
                    </div>
                    <div className="group-tile-cap">
                      <span>{img.original_name}</span>
                      {assigned ? <span>{img.assigned_group_id}</span> : null}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
          {!loading && !poolCount ? <p className="empty">Keine Treffer für diesen Filter.</p> : null}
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
                    <StillThumb path={still.path} name={still.legacy_name} assetId={still.asset_id} />
                  </div>
                  <label className="group-tile-check">
                    <input
                      type="checkbox"
                      checked
                      disabled={busy}
                      onChange={() => void removeImage(still.legacy_name)}
                    />
                    dabei
                  </label>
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
