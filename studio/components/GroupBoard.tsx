"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { draftKeysForMembers, pathsSharedAcrossWorks } from "@/lib/group-draft";
import { mediaUrl } from "@/lib/media";
import type { FlatAsset } from "@/lib/types";

type AssetsResponse = {
  ok?: boolean;
  assets?: FlatAsset[];
  error?: string;
};

function fileLabel(asset: FlatAsset): string {
  const base = (asset.path || "").split("/").pop() || asset.asset_id;
  return base;
}

function Thumb({
  asset,
  eagerVideo = false,
}: {
  asset: FlatAsset;
  eagerVideo?: boolean;
}) {
  // assetId erzwingt per-Asset-Thumb — kein gemeinsames Work-Preview
  const thumbUrl = mediaUrl(asset.path, { thumb: true, assetId: asset.asset_id });
  const fullUrl = mediaUrl(asset.path);
  const [broken, setBroken] = useState(false);
  if (asset.kind === "video") {
    if (!eagerVideo) {
      if (!broken) {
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
      return (
        <div className="group-video-placeholder" aria-label="Video">
          <span>▶ Video</span>
          <small>{fileLabel(asset)}</small>
        </div>
      );
    }
    if (broken) {
      return (
        <div className="group-video-placeholder" aria-label="Video fehlt">
          <span>Video fehlt</span>
          <small>{fileLabel(asset)}</small>
        </div>
      );
    }
    return (
      <video
        muted
        preload="metadata"
        playsInline
        src={`${fullUrl}#t=0.1`}
        onError={() => setBroken(true)}
      />
    );
  }
  if (broken) {
    return (
      <div className="group-video-placeholder" aria-label="Bild fehlt">
        <span>Bild fehlt</span>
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

function MemberCard({
  asset,
  on,
  isPri,
  sharedWarn,
  onToggle,
  onPrimary,
}: {
  asset: FlatAsset;
  on: boolean;
  isPri: boolean;
  sharedWarn?: boolean;
  onToggle: () => void;
  onPrimary: () => void;
}) {
  return (
    <div className={`group-suggest-card${on ? " on" : " off"}${isPri ? " is-primary" : ""}`}>
      <button
        type="button"
        className="group-suggest-thumb"
        onClick={onPrimary}
        title="Als Primary (Vorschaubild)"
      >
        <Thumb asset={asset} />
        {asset.kind === "video" ? <span className="group-badge">Video</span> : null}
        {!on ? <span className="group-badge group-badge-out">raus</span> : null}
      </button>
      <div className="group-suggest-meta">
        <code>{asset.asset_id}</code>
        <span className="group-file">{fileLabel(asset)}</span>
        <span>
          {asset.kind} · Jahr {asset.year || "—"}
          {sharedWarn ? " · Datei in mehreren Werken" : ""}
        </span>
        <div className="group-bucket-actions">
          <button type="button" className={on ? "ghost" : undefined} onClick={onToggle}>
            {on ? "Rausnehmen" : "Wieder dabei"}
          </button>
          {on ? (
            <button type="button" className="ghost" onClick={onPrimary} disabled={isPri}>
              {isPri ? "Primary ✓" : "Primary"}
            </button>
          ) : null}
        </div>
      </div>
    </div>
  );
}

export function GroupBoard() {
  const [assets, setAssets] = useState<FlatAsset[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [queueFilter, setQueueFilter] = useState<"multi" | "all" | "temp" | "video">("multi");
  const [index, setIndex] = useState(0);
  const [draftKeys, setDraftKeys] = useState<string[]>([]);
  const [primaryKey, setPrimaryKey] = useState<string | null>(null);
  const [year, setYear] = useState("");
  const [title, setTitle] = useState("");
  const [addQuery, setAddQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const [doneIds, setDoneIds] = useState<Set<string>>(() => new Set());
  /** Session: rausgenommene Pfade/IDs bleiben in anderen Queue-Werken unchecked. */
  const [blockedPaths, setBlockedPaths] = useState<Set<string>>(() => new Set());
  const [blockedAssetIds, setBlockedAssetIds] = useState<Set<string>>(() => new Set());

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
  const pathDupes = useMemo(() => pathsSharedAcrossWorks(assets), [assets]);

  const queue = useMemo(() => {
    return cards.filter((c) => {
      if (doneIds.has(c.work_id)) return false;
      if (queueFilter === "multi") return c.members.length >= 2;
      if (queueFilter === "temp") return /^MH-TEMP/i.test(c.work_id);
      if (queueFilter === "video") return c.members.some((m) => m.kind === "video");
      return true;
    });
  }, [cards, queueFilter, doneIds]);

  const emptyHint = useMemo(() => {
    if (loading || queue.length) return null;
    if (queueFilter === "multi") {
      return "Keine Mehrfach-Gruppen — Filter auf „mit Video“ oder „alle Werke“ stellen.";
    }
    return "Warteschlange leer.";
  }, [loading, queue.length, queueFilter]);

  const safeIndex = queue.length ? Math.min(index, queue.length - 1) : 0;
  const current = queue[safeIndex] || null;

  // Werkwechsel: Draft = Members minus session-gesperrte Duplikate (path / asset_id)
  useEffect(() => {
    if (!current) {
      setDraftKeys([]);
      setPrimaryKey(null);
      setYear("");
      setTitle("");
      return;
    }
    const keys = draftKeysForMembers(current.members, blockedPaths, blockedAssetIds);
    setDraftKeys(keys);
    const primaryStill = current.members.find(
      (m) => m.kind === "still" && keys.includes(m.key)
    );
    const primary =
      primaryStill?.key || keys[0] || current.members.find((m) => m.kind === "still")?.key || null;
    setPrimaryKey(primary && keys.includes(primary) ? primary : keys[0] || null);
    setYear(current.year || "");
    setTitle(current.title || "");
    setStatus(null);
    setAddQuery("");
  }, [current?.work_id]); // eslint-disable-line react-hooks/exhaustive-deps

  const draftSet = useMemo(() => new Set(draftKeys), [draftKeys]);
  const draftAssets = useMemo(
    () => assets.filter((a) => draftSet.has(a.key)),
    [assets, draftSet]
  );
  const primaryAsset = draftAssets.find((a) => a.key === primaryKey) || draftAssets[0] || null;
  const inGroup = useMemo(
    () => (current?.members || []).filter((m) => draftSet.has(m.key)),
    [current, draftSet]
  );
  const outGroup = useMemo(
    () => (current?.members || []).filter((m) => !draftSet.has(m.key)),
    [current, draftSet]
  );
  const extraDraft = useMemo(
    () => draftAssets.filter((a) => !(current?.members || []).some((m) => m.key === a.key)),
    [draftAssets, current]
  );
  const dupeCount = useMemo(() => {
    if (!current) return 0;
    return current.members.filter((m) => pathDupes.has(m.path)).length;
  }, [current, pathDupes]);

  const addHits = useMemo(() => {
    const q = addQuery.trim().toLowerCase();
    if (q.length < 2) return [];
    return assets
      .filter((a) => !draftSet.has(a.key))
      .filter((a) =>
        [a.work_id, a.asset_id, a.path, a.year, a.title].join(" ").toLowerCase().includes(q)
      )
      .slice(0, 40);
  }, [addQuery, assets, draftSet]);

  function toggleDraft(asset: FlatAsset) {
    // Must receive FlatAsset — passing asset.key (string) makes .key/.path undefined
    // and deselection never removes the real draft key.
    const key = asset.key;
    if (!key || !asset.path) return;
    setDraftKeys((prev) => {
      if (prev.includes(key)) {
        setBlockedPaths((bp) => new Set(bp).add(asset.path));
        setBlockedAssetIds((ba) => new Set(ba).add(asset.asset_id));
        const next = prev.filter((k) => k !== key);
        setPrimaryKey((p) => (p === key ? next[0] || null : p));
        return next;
      }
      setBlockedPaths((bp) => {
        if (!bp.has(asset.path)) return bp;
        const next = new Set(bp);
        next.delete(asset.path);
        return next;
      });
      setBlockedAssetIds((ba) => {
        if (!ba.has(asset.asset_id)) return ba;
        const next = new Set(ba);
        next.delete(asset.asset_id);
        return next;
      });
      return [...prev, key];
    });
  }

  function go(delta: number) {
    if (!queue.length) return;
    setIndex((i) => {
      const n = i + delta;
      if (n < 0) return 0;
      if (n >= queue.length) return queue.length - 1;
      return n;
    });
  }

  function skip() {
    if (!current) return;
    setDoneIds((prev) => new Set(prev).add(current.work_id));
  }

  async function confirmGroup() {
    if (!draftKeys.length || !primaryKey) {
      setStatus("Mindestens ein Medium + Primary.");
      return;
    }
    if (!year.trim()) {
      setStatus("Jahr setzen (YYYY oder XXXX).");
      return;
    }
    setBusy(true);
    setStatus(null);
    try {
      const res = await fetch("/api/group", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          keys: draftKeys,
          primary_key: primaryKey,
          year: year.trim(),
          title: title.trim() || undefined,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      if (current) {
        setDoneIds((prev) => new Set(prev).add(current.work_id));
      }
      setStatus(`Übernommen → ${data.work_id}`);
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
            Bestehende Pipeline-Gruppe prüfen · falsch Zugeordnete rausnehmen · ggf. dazunehmen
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
            <option value="multi">Mehrfach-Gruppen</option>
            <option value="video">mit Video</option>
            <option value="temp">MH-TEMP</option>
            <option value="all">alle Werke</option>
          </select>
          <button type="button" className="ghost" onClick={() => void reload()} disabled={loading}>
            Neu laden
          </button>
        </div>
      </header>

      {error ? <p className="group-error">{error}</p> : null}
      {status ? <p className="group-status">{status}</p> : null}

      <div className="group-nav">
        <button type="button" className="ghost" onClick={() => go(-1)} disabled={!queue.length || safeIndex <= 0}>
          ← Zurück
        </button>
        <span className="count">
          {queue.length ? `${safeIndex + 1} / ${queue.length}` : loading ? "…" : "0"}
          {current ? ` · ${current.work_id} · ${current.members.length} Medien` : ""}
        </span>
        <button
          type="button"
          className="ghost"
          onClick={() => go(1)}
          disabled={!queue.length || safeIndex >= queue.length - 1}
        >
          Weiter →
        </button>
        <button type="button" className="ghost" onClick={skip} disabled={!current}>
          Überspringen
        </button>
      </div>

      {!current && !loading ? <p className="empty">{emptyHint}</p> : null}
      {loading ? <p className="empty">Lade Katalog…</p> : null}

      {current ? (
        <div className="group-review">
          <section className="group-hero" aria-label="Primary">
            {primaryAsset ? (
              <div className="group-hero-media">
                <Thumb asset={primaryAsset} eagerVideo />
              </div>
            ) : (
              <div className="group-hero-media placeholder">kein Medium</div>
            )}
            <div className="group-form">
              <p className="group-drop-hint" style={{ marginTop: 0 }}>
                Gruppe <code>{current.work_id}</code> — {inGroup.length} dabei
                {outGroup.length ? `, ${outGroup.length} rausgenommen` : ""}
              </p>
              {dupeCount > 0 ? (
                <p className="group-error">
                  {dupeCount} Medien teilen Dateipfade mit anderen Werken — oft Ursache für
                  „immer dasselbe“ Asset. Rausnehmen gilt sessionweit.
                </p>
              ) : null}
              <label>
                Jahr
                <input
                  value={year}
                  onChange={(e) => setYear(e.target.value)}
                  placeholder="2023 oder XXXX"
                />
              </label>
              <label>
                Titel (optional)
                <input value={title} onChange={(e) => setTitle(e.target.value)} />
              </label>
              <div className="group-form-actions">
                <button type="button" className="ghost" onClick={skip} disabled={busy}>
                  Überspringen
                </button>
                <button type="button" onClick={() => void confirmGroup()} disabled={busy || !draftKeys.length}>
                  {busy ? "…" : "Gruppe übernehmen"}
                </button>
              </div>
            </div>
          </section>

          <section className="group-suggestions" aria-label="Gruppenmitglieder">
            <h2>
              In der Gruppe <span className="count">{inGroup.length}</span>
            </h2>
            <p className="group-drop-hint">
              Bestehende Zuordnung. Falsch → „Rausnehmen“. Dateiname hilft bei ähnlichen Previews.
            </p>
            <div className="group-suggest-grid">
              {inGroup.map((asset) => (
                <MemberCard
                  key={asset.key}
                  asset={asset}
                  on
                  isPri={primaryKey === asset.key}
                  sharedWarn={pathDupes.has(asset.path)}
                  onToggle={() => toggleDraft(asset)}
                  onPrimary={() => setPrimaryKey(asset.key)}
                />
              ))}
            </div>

            {outGroup.length ? (
              <>
                <h2>
                  Rausgenommen <span className="count">{outGroup.length}</span>
                </h2>
                <p className="group-drop-hint">
                  Bleiben eigene Dateien/Werke. „Wieder dabei“ macht die Zuordnung rückgängig.
                </p>
                <div className="group-suggest-grid">
                  {outGroup.map((asset) => (
                    <MemberCard
                      key={asset.key}
                      asset={asset}
                      on={false}
                      isPri={false}
                      sharedWarn={pathDupes.has(asset.path)}
                      onToggle={() => toggleDraft(asset)}
                      onPrimary={() => {
                        toggleDraft(asset);
                        setPrimaryKey(asset.key);
                      }}
                    />
                  ))}
                </div>
              </>
            ) : null}

            <div className="group-add">
              <h3>Dazu nehmen</h3>
              <input
                type="search"
                value={addQuery}
                onChange={(e) => setAddQuery(e.target.value)}
                placeholder="Suche andere ID / Datei (mind. 2 Zeichen)…"
                autoComplete="off"
              />
              {addHits.length ? (
                <div className="group-dense-grid group-add-hits">
                  {addHits.map((asset) => (
                    <button
                      key={asset.key}
                      type="button"
                      className="group-card"
                      onClick={() => toggleDraft(asset)}
                      title={`${asset.work_id}\n${asset.path}`}
                    >
                      <div className="group-card-thumb">
                        <Thumb asset={asset} />
                        {asset.kind === "video" ? <span className="group-badge">Video</span> : null}
                      </div>
                      <div className="group-card-meta">
                        <span className="group-card-id">{asset.work_id}</span>
                        <span className="group-card-year">{fileLabel(asset)}</span>
                      </div>
                    </button>
                  ))}
                </div>
              ) : null}
            </div>

            {extraDraft.length ? (
              <div className="group-extra">
                <h3>Zusätzlich in der Gruppe</h3>
                <div className="group-suggest-grid">
                  {extraDraft.map((asset) => (
                    <MemberCard
                      key={asset.key}
                      asset={asset}
                      on
                      isPri={primaryKey === asset.key}
                      onToggle={() => toggleDraft(asset)}
                      onPrimary={() => setPrimaryKey(asset.key)}
                    />
                  ))}
                </div>
              </div>
            ) : null}
          </section>
        </div>
      ) : null}
    </div>
  );
}
