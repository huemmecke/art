"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { mediaUrl } from "@/lib/media";
import type { FlatAsset } from "@/lib/types";

type AssetsResponse = {
  ok?: boolean;
  assets?: FlatAsset[];
  error?: string;
};

function fileLabel(asset: FlatAsset): string {
  return (asset.path || "").split("/").pop() || asset.asset_id;
}

function Thumb({ asset }: { asset: FlatAsset }) {
  const thumbUrl = mediaUrl(asset.path, { thumb: true, assetId: asset.asset_id });
  const [broken, setBroken] = useState(false);
  if (broken || asset.kind === "video") {
    if (!broken && asset.kind === "video") {
      return (
        <img
          loading="lazy"
          decoding="async"
          alt=""
          src={thumbUrl}
          onError={() => setBroken(true)}
        />
      );
    }
    if (asset.kind === "video") {
      return (
        <div className="group-video-placeholder" aria-label="Video">
          <span>▶</span>
          <small>{fileLabel(asset)}</small>
        </div>
      );
    }
    return (
      <div className="group-video-placeholder" aria-label="fehlt">
        <span>?</span>
        <small>{fileLabel(asset)}</small>
      </div>
    );
  }
  return (
    <img
      loading="lazy"
      decoding="async"
      alt=""
      src={thumbUrl}
      onError={() => setBroken(true)}
    />
  );
}

type WorkCard = {
  work_id: string;
  year: string;
  title: string;
  members: FlatAsset[];
};

function buildWorkCards(assets: FlatAsset[]): WorkCard[] {
  const map = new Map<string, WorkCard>();
  const seen = new Set<string>();
  for (const a of assets) {
    if (seen.has(a.key)) continue;
    seen.add(a.key);
    let card = map.get(a.work_id);
    if (!card) {
      card = { work_id: a.work_id, year: a.year, title: a.title, members: [] };
      map.set(a.work_id, card);
    }
    card.members.push(a);
  }
  const cards = [...map.values()];
  cards.sort((a, b) => {
    const d = b.members.length - a.members.length;
    if (d) return d;
    return a.work_id.localeCompare(b.work_id, "en");
  });
  return cards;
}

/**
 * Links: alle Assets — Klick weist der aktiven Gruppe rechts zu.
 * Rechts: aktuelle Gruppe — Haken = bleibt, Abhaken = raus.
 * Pfeile: Gruppen durchklicken.
 */
export function GroupBoard() {
  const [assets, setAssets] = useState<FlatAsset[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [queueFilter, setQueueFilter] = useState<"multi" | "all" | "temp" | "video">("all");
  const [index, setIndex] = useState(0);
  const [draftKeys, setDraftKeys] = useState<string[]>([]);
  const [primaryKey, setPrimaryKey] = useState<string | null>(null);
  const [year, setYear] = useState("");
  const [poolQuery, setPoolQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const [doneIds, setDoneIds] = useState<Set<string>>(() => new Set());

  const reload = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/assets");
      const data = (await res.json()) as AssetsResponse;
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      setAssets(data.assets || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const cards = useMemo(() => buildWorkCards(assets), [assets]);

  const queue = useMemo(() => {
    return cards.filter((c) => {
      if (doneIds.has(c.work_id)) return false;
      if (queueFilter === "multi") return c.members.length >= 2;
      if (queueFilter === "temp") return /^MH-TEMP/i.test(c.work_id);
      if (queueFilter === "video") return c.members.some((m) => m.kind === "video");
      return true;
    });
  }, [cards, queueFilter, doneIds]);

  const safeIndex = queue.length ? Math.min(index, queue.length - 1) : 0;
  const current = queue[safeIndex] || null;

  useEffect(() => {
    if (!current) {
      setDraftKeys([]);
      setPrimaryKey(null);
      setYear("");
      return;
    }
    const keys = current.members.map((m) => m.key);
    setDraftKeys(keys);
    setPrimaryKey(
      current.members.find((m) => m.kind === "still")?.key || keys[0] || null
    );
    setYear(current.year || "");
    setStatus(null);
  }, [current?.work_id]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const t = e.target as HTMLElement | null;
      if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT")) {
        return;
      }
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        go(-1);
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        go(1);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [queue.length]);

  const draftSet = useMemo(() => new Set(draftKeys), [draftKeys]);

  const byKey = useMemo(() => {
    const m = new Map<string, FlatAsset>();
    for (const a of assets) m.set(a.key, a);
    return m;
  }, [assets]);

  const groupAssets = useMemo(() => {
    return draftKeys.map((k) => byKey.get(k)).filter(Boolean) as FlatAsset[];
  }, [draftKeys, byKey]);

  const poolAssets = useMemo(() => {
    const q = poolQuery.trim().toLowerCase();
    let list = assets;
    if (q) {
      list = list.filter((a) =>
        [a.work_id, a.asset_id, a.path, a.year, a.title].join(" ").toLowerCase().includes(q)
      );
    }
    return list;
  }, [assets, poolQuery]);

  function assignToGroup(asset: FlatAsset) {
    const key = asset.key;
    if (!key || draftSet.has(key)) return;
    setDraftKeys((prev) => [...prev, key]);
    if (!primaryKey) setPrimaryKey(key);
  }

  function setChecked(asset: FlatAsset, checked: boolean) {
    const key = asset.key;
    if (!key) return;
    if (checked) {
      setDraftKeys((prev) => (prev.includes(key) ? prev : [...prev, key]));
      return;
    }
    setDraftKeys((prev) => {
      const next = prev.filter((k) => k !== key);
      setPrimaryKey((p) => (p === key ? next[0] || null : p));
      return next;
    });
  }

  function go(delta: number) {
    if (!queue.length) return;
    setIndex((i) => Math.max(0, Math.min(queue.length - 1, i + delta)));
  }

  async function saveGroup() {
    if (!draftKeys.length) {
      setStatus("Gruppe ist leer — mindestens ein Medium.");
      return;
    }
    const primary = primaryKey && draftSet.has(primaryKey) ? primaryKey : draftKeys[0];
    const y = (year || current?.year || "XXXX").trim() || "XXXX";
    setBusy(true);
    setStatus(null);
    try {
      const res = await fetch("/api/group", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          keys: draftKeys,
          primary_key: primary,
          year: y,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      if (current) setDoneIds((prev) => new Set(prev).add(current.work_id));
      setStatus(`Gespeichert → ${data.work_id}`);
      await reload();
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const emptyHint =
    queueFilter === "multi"
      ? "Keine Mehrfach-Gruppen — Filter auf „alle Werke“ stellen."
      : "Keine Gruppe.";

  return (
    <div className="group-page">
      <header className="group-header">
        <div>
          <h1 className="group-title">Gruppieren</h1>
          <p className="group-sub">
            Links alle Assets — Klick weist der Gruppe rechts zu. Rechts Haken ab = raus.
            Pfeile ← → wechseln die Gruppe.
          </p>
        </div>
        <div className="group-header-actions">
          <select
            value={queueFilter}
            onChange={(e) => {
              setQueueFilter(e.target.value as typeof queueFilter);
              setIndex(0);
            }}
            aria-label="Warteschlange"
          >
            <option value="all">alle Gruppen</option>
            <option value="multi">Mehrfach-Gruppen</option>
            <option value="video">mit Video</option>
            <option value="temp">MH-TEMP</option>
          </select>
          <button type="button" className="ghost" onClick={() => void reload()} disabled={loading}>
            Neu laden
          </button>
        </div>
      </header>

      {error ? <p className="group-error">{error}</p> : null}
      {status ? <p className="group-status">{status}</p> : null}

      <div className="group-nav">
        <button
          type="button"
          className="ghost"
          onClick={() => go(-1)}
          disabled={!queue.length || safeIndex <= 0}
          aria-label="Vorherige Gruppe"
        >
          ←
        </button>
        <span className="count">
          {queue.length ? `${safeIndex + 1} / ${queue.length}` : loading ? "…" : "0"}
          {current ? ` · ${current.work_id}` : ""}
        </span>
        <button
          type="button"
          className="ghost"
          onClick={() => go(1)}
          disabled={!queue.length || safeIndex >= queue.length - 1}
          aria-label="Nächste Gruppe"
        >
          →
        </button>
        <label className="group-year-inline">
          Jahr
          <input
            value={year}
            onChange={(e) => setYear(e.target.value)}
            placeholder="YYYY"
            size={6}
          />
        </label>
        <button type="button" onClick={() => void saveGroup()} disabled={!current || busy || !draftKeys.length}>
          {busy ? "…" : "Speichern"}
        </button>
      </div>

      {loading ? <p className="empty">Lade Katalog…</p> : null}
      {!current && !loading ? <p className="empty">{emptyHint}</p> : null}

      {current ? (
        <div className="group-split">
          <section className="group-pane group-pane-pool" aria-label="Alle Assets">
            <div className="group-pane-head">
              <h2>
                Alle Assets <span className="count">{poolAssets.length}</span>
              </h2>
            </div>
            <input
              type="search"
              className="group-pool-search"
              value={poolQuery}
              onChange={(e) => setPoolQuery(e.target.value)}
              placeholder="Suchen (ID, Datei, Jahr)"
              autoComplete="off"
            />
            <div className="group-tile-grid group-tile-grid-pool">
              {poolAssets.map((asset) => {
                const inGroup = draftSet.has(asset.key);
                return (
                  <button
                    key={asset.key}
                    type="button"
                    className={`group-tile group-tile-add${inGroup ? " is-assigned" : ""}`}
                    onClick={() => assignToGroup(asset)}
                    disabled={inGroup}
                    title={
                      inGroup
                        ? `Schon in der Gruppe: ${fileLabel(asset)}`
                        : `Zur Gruppe: ${asset.work_id}\n${asset.path}`
                    }
                  >
                    <div className="group-tile-media">
                      <Thumb asset={asset} />
                      {asset.kind === "video" ? <span className="group-badge">Video</span> : null}
                      {inGroup ? (
                        <span className="group-badge group-badge-in">in Gruppe</span>
                      ) : (
                        <span className="group-badge group-badge-add">+</span>
                      )}
                    </div>
                    <div className="group-tile-cap">
                      <span>{asset.work_id}</span>
                      <span>{fileLabel(asset)}</span>
                    </div>
                  </button>
                );
              })}
            </div>
            {!poolAssets.length ? <p className="empty">Keine Treffer.</p> : null}
          </section>

          <section className="group-pane" aria-label="Aktuelle Gruppe">
            <div className="group-pane-head">
              <h2>
                Gruppe {current.work_id}{" "}
                <span className="count">{groupAssets.length}</span>
              </h2>
            </div>
            {groupAssets.length === 0 ? (
              <p className="empty">Leer — links ein Asset anklicken zum Zuweisen.</p>
            ) : (
              <div className="group-tile-grid">
                {groupAssets.map((asset) => {
                  const isPri = primaryKey === asset.key;
                  return (
                    <div
                      key={asset.key}
                      className={`group-tile${isPri ? " is-primary" : ""}`}
                    >
                      <button
                        type="button"
                        className="group-tile-media"
                        onClick={() => setPrimaryKey(asset.key)}
                        title="Als Hauptbild"
                      >
                        <Thumb asset={asset} />
                        {asset.kind === "video" ? <span className="group-badge">Video</span> : null}
                        {isPri ? <span className="group-badge group-badge-pri">Haupt</span> : null}
                      </button>
                      <label className="group-tile-check">
                        <input
                          type="checkbox"
                          checked
                          onChange={(e) => setChecked(asset, e.target.checked)}
                        />
                        dabei
                      </label>
                      <div className="group-tile-cap" title={asset.path}>
                        {fileLabel(asset)}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        </div>
      ) : null}
    </div>
  );
}
