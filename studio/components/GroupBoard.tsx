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

type DragPayload = {
  key: string;
  from: "pool" | "group";
};

function mediaSrc(filePath: string, assetId?: string) {
  return mediaUrl(filePath, { thumb: true, assetId });
}

function StillThumb({
  path,
  name,
  assetId,
  rotation = 0,
}: {
  path: string;
  name: string;
  assetId?: string;
  rotation?: number;
}) {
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
      draggable={false}
      src={mediaSrc(path, assetId)}
      style={{ transform: `rotate(${rotation}deg)` }}
      onError={() => setBroken(true)}
    />
  );
}

function RotateButton({ onRotate }: { onRotate: () => void }) {
  return (
    <button
      type="button"
      className="group-tile-rotate"
      title="Um 90° drehen"
      onClick={(e) => {
        e.preventDefault();
        e.stopPropagation();
        onRotate();
      }}
      onMouseDown={(e) => e.stopPropagation()}
    >
      90°
    </button>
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
  const [pool, setPool] = useState<"videos" | "images">("images");
  const [dropTarget, setDropTarget] = useState<"pool" | "group" | null>(null);
  const [rotations, setRotations] = useState<Record<string, number>>({});
  const [tileSize, setTileSize] = useState(112);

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
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  useEffect(() => {
    const saved = Number(window.localStorage.getItem("gruppieren-tile-size") || "112");
    if (Number.isFinite(saved)) setTileSize(Math.min(216, Math.max(64, saved)));
    fetch("/api/asset-rotation")
      .then((r) => r.json())
      .then((data: { rotations?: Record<string, number> }) => setRotations(data.rotations || {}))
      .catch(() => setRotations({}));
  }, []);

  function changeTileSize(next: number) {
    const size = Math.min(216, Math.max(64, next));
    setTileSize(size);
    window.localStorage.setItem("gruppieren-tile-size", String(size));
  }

  async function rotateKey(key: string) {
    const before = rotations[key] || 0;
    const optimistic = (before + 90) % 360;
    setRotations((prev) => ({ ...prev, [key]: optimistic }));
    try {
      const res = await fetch("/api/asset-rotation", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ key, delta: 90 }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      setRotations((prev) => ({ ...prev, [key]: data.degrees || 0 }));
    } catch (err) {
      setRotations((prev) => ({ ...prev, [key]: before }));
      setStatus(err instanceof Error ? err.message : String(err));
    }
  }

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

  const openImages = useMemo(() => {
    const q = query.trim().toLowerCase();
    return images.filter((img) => {
      if (img.assigned_group_id) return false;
      if (q && !img.original_name.toLowerCase().includes(q) && !img.asset_id.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [images, query]);

  const openVideos = useMemo(() => {
    const q = query.trim().toLowerCase();
    return videos.filter((v) => {
      if (v.assigned_work_id) return false;
      if (q && !v.original_name.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [videos, query]);

  function moveImageLocal(key: string, groupId: string | null) {
    const img = images.find((item) => item.key === key);
    if (!img) return;
    setImages((prev) =>
      prev.map((item) => (item.key === key ? { ...item, assigned_group_id: groupId } : item))
    );
    setGroups((prev) => {
      const still: Still = {
        key: img.key,
        asset_id: img.asset_id,
        path: img.path,
        legacy_name: img.original_name,
      };
      let next = prev.map((g) => ({
        ...g,
        stills: g.stills.filter((s) => s.key !== key),
      }));
      if (groupId) {
        const exists = next.some((g) => g.work_id === groupId);
        if (!exists) {
          next = [...next, { work_id: groupId, year: "", title: groupId, stills: [still] }];
        } else {
          next = next.map((g) =>
            g.work_id === groupId ? { ...g, stills: [...g.stills, still] } : g
          );
        }
      }
      return next.filter((g) => g.stills.length > 0);
    });
  }

  async function persistImage(key: string, groupId: string | null) {
    const res = await fetch("/api/image-group", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ original_names: [key], group_id: groupId }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  }

  async function assignImage(key: string, groupId: string | null) {
    const before = images.find((item) => item.key === key)?.assigned_group_id ?? null;
    if (before === groupId) return;
    moveImageLocal(key, groupId);
    setStatus(groupId ? `→ ${groupId}` : "zurück in den Pool");
    try {
      await persistImage(key, groupId);
    } catch (err) {
      moveImageLocal(key, before);
      setStatus(err instanceof Error ? err.message : String(err));
    }
  }

  function onDragStart(e: React.DragEvent, payload: DragPayload) {
    e.dataTransfer.setData("application/json", JSON.stringify(payload));
    e.dataTransfer.effectAllowed = "move";
  }

  function readDrag(e: React.DragEvent): DragPayload | null {
    try {
      return JSON.parse(e.dataTransfer.getData("application/json")) as DragPayload;
    } catch {
      return null;
    }
  }

  const poolCount = pool === "videos" ? openVideos.length : openImages.length;

  return (
    <div className="group-page">
      <header className="group-header">
        <div>
          <h1 className="group-title">Gruppieren</h1>
          <p className="group-sub">
            Links die nicht zugeordneten Bilder. Rechts die aktive Gruppe. Karten per Ziehen
            verschieben.
          </p>
        </div>
        <div className="group-header-actions">
          <label className="group-size-control">
            Vorschau
            <input
              type="range"
              min={64}
              max={216}
              step={8}
              value={tileSize}
              onChange={(e) => changeTileSize(Number(e.target.value))}
            />
            <span>{tileSize}px</span>
          </label>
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
      </div>

      {loading ? <p className="empty">Lade…</p> : null}

      <div className="group-split" style={{ ["--group-tile-min" as string]: `${tileSize}px` }}>
        <section
          className={`group-pane group-pane-pool${dropTarget === "pool" ? " is-drop" : ""}`}
          aria-label="Nicht zugeordnet"
          onDragOver={(e) => {
            e.preventDefault();
            setDropTarget("pool");
          }}
          onDragLeave={() => setDropTarget((cur) => (cur === "pool" ? null : cur))}
          onDrop={(e) => {
            e.preventDefault();
            setDropTarget(null);
            const payload = readDrag(e);
            if (payload?.from === "group") void assignImage(payload.key, null);
          }}
        >
          <div className="group-pane-head">
            <div className="group-pool-tabs">
              <button
                type="button"
                className={pool === "images" ? undefined : "ghost"}
                onClick={() => setPool("images")}
              >
                Bilder
              </button>
              <button
                type="button"
                className={pool === "videos" ? undefined : "ghost"}
                onClick={() => setPool("videos")}
              >
                Videos
              </button>
            </div>
            <span className="count">{poolCount} offen</span>
          </div>
          <input
            type="search"
            className="group-pool-search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Name suchen…"
            autoComplete="off"
          />

          {pool === "videos" ? (
            <div className="group-video-grid">
              {openVideos.map((video) => (
                <div key={video.key} className="group-video-tile" title={video.original_name}>
                  <img
                    loading="lazy"
                    alt=""
                    src={`/api/video-poster?name=${encodeURIComponent(video.original_name)}`}
                    style={{ transform: `rotate(${rotations[video.key] || 0}deg)` }}
                  />
                  <RotateButton onRotate={() => void rotateKey(video.key)} />
                </div>
              ))}
            </div>
          ) : (
            <div className="group-tile-grid group-tile-grid-pool">
              {openImages.map((img) => (
                <div
                  key={img.key}
                  className="group-tile group-tile-add"
                  draggable
                  title={img.original_name}
                  onDragStart={(e) => onDragStart(e, { key: img.key, from: "pool" })}
                >
                  <div className="group-tile-media">
                    <StillThumb
                      path={img.path}
                      name={img.original_name}
                      assetId={img.asset_id}
                      rotation={rotations[img.key] || 0}
                    />
                    <RotateButton onRotate={() => void rotateKey(img.key)} />
                  </div>
                  <div className="group-tile-cap">
                    <span>{img.original_name}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
          {!loading && !poolCount ? <p className="empty">Keine offenen Treffer.</p> : null}
        </section>

        <section
          className={`group-pane${dropTarget === "group" ? " is-drop" : ""}`}
          aria-label="Bildgruppe"
          onDragOver={(e) => {
            e.preventDefault();
            setDropTarget("group");
          }}
          onDragLeave={() => setDropTarget((cur) => (cur === "group" ? null : cur))}
          onDrop={(e) => {
            e.preventDefault();
            setDropTarget(null);
            const payload = readDrag(e);
            if (payload && current) void assignImage(payload.key, current.work_id);
          }}
        >
          <div className="group-pane-head">
            <h2>
              {current ? `Gruppe ${current.work_id}` : "Keine Gruppe"}{" "}
              <span className="count">{current?.stills.length ?? 0}</span>
            </h2>
          </div>
          {current ? (
            <div className="group-tile-grid">
              {current.stills.map((still) => (
                <div
                  key={still.key}
                  className="group-tile"
                  draggable
                  onDragStart={(e) => onDragStart(e, { key: still.key, from: "group" })}
                >
                  <div className="group-tile-media">
                    <StillThumb
                      path={still.path}
                      name={still.legacy_name}
                      assetId={still.asset_id}
                      rotation={rotations[still.key] || 0}
                    />
                    <RotateButton onRotate={() => void rotateKey(still.key)} />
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
