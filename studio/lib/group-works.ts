import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { loadCatalog, saveCatalog } from "@/lib/catalog";
import { resolveDataRoot } from "@/lib/paths";
import type { CatalogFile, FlatAsset, MediaMember, Work } from "@/lib/types";

export type { FlatAsset };

export type GroupRequest = {
  keys: string[];
  primary_key: string;
  year: string;
  title?: string;
};

export type GroupResult = {
  work_id: string;
  renamed: string[];
  removed_works: string[];
  work: Work;
};

const VIDEO_RE = /\.(mov|mp4|m4v)$/i;

/** Stabiler, eindeutiger Key — asset_id allein kollidiert oft (Still+Video gleiche ID). */
export function flatAssetKey(workId: string, assetId: string, filePath: string): string {
  return `${workId}::${assetId}::${filePath || ""}`;
}

function nowIso(): string {
  return new Date().toISOString().replace(/\.\d{3}Z$/, "+00:00");
}

function allMembers(work: Work): Array<MediaMember & { bucket: "stills" | "framed" | "videos" }> {
  const m = work.members || {};
  return [
    ...(m.stills || []).map((x) => ({ ...x, bucket: "stills" as const })),
    ...(m.framed || []).map((x) => ({ ...x, bucket: "framed" as const })),
    ...(m.videos || []).map((x) => ({ ...x, bucket: "videos" as const })),
  ];
}

function memberCount(work: Work): number {
  return allMembers(work).length;
}

function kindOf(member: MediaMember, bucket: string): FlatAsset["kind"] {
  if (bucket === "videos" || VIDEO_RE.test(member.path || "") || member.role === "video") {
    return "video";
  }
  if (bucket === "framed" || member.role === "framed") return "framed";
  return "still";
}

export function flattenAssets(catalog: CatalogFile): FlatAsset[] {
  const out: FlatAsset[] = [];
  for (const work of catalog.works || []) {
    const wid = work.work_id || "";
    if (!wid) continue;
    const year = work.creation_year?.value != null ? String(work.creation_year.value) : "";
    const title = work.catalog?.title || "";
    const count = memberCount(work);
    for (const mem of allMembers(work)) {
      if (!mem.path || !mem.asset_id) continue;
      out.push({
        key: flatAssetKey(wid, mem.asset_id, mem.path),
        work_id: wid,
        asset_id: mem.asset_id,
        path: mem.path,
        role: mem.role || "",
        kind: kindOf(mem, mem.bucket),
        year,
        title,
        member_count: count,
      });
    }
  }
  // Exakte Duplikate (gleiche work+id+path) raus — sonst React-Key-Crash
  const seen = new Set<string>();
  const unique: FlatAsset[] = [];
  for (const a of out) {
    if (seen.has(a.key)) continue;
    seen.add(a.key);
    unique.push(a);
  }
  unique.sort((a, b) => a.path.localeCompare(b.path, "en"));
  return unique;
}

/** Same file listed under more than one work_id — common after bad merges. */
export function pathsSharedAcrossWorks(assets: FlatAsset[]): Map<string, string[]> {
  const byPath = new Map<string, Set<string>>();
  for (const a of assets) {
    if (!a.path) continue;
    let set = byPath.get(a.path);
    if (!set) {
      set = new Set();
      byPath.set(a.path, set);
    }
    set.add(a.work_id);
  }
  const dups = new Map<string, string[]>();
  for (const [p, ids] of byPath) {
    if (ids.size > 1) dups.set(p, [...ids].sort());
  }
  return dups;
}

/** Session-Sperre: nur Pfad — asset_id ist oft nicht eindeutig (Still+Video). */
export function isAssetSessionBlocked(
  asset: Pick<FlatAsset, "path" | "asset_id">,
  blockedPaths: Set<string>,
  _blockedAssetIds: Set<string> = new Set()
): boolean {
  if (asset.path && blockedPaths.has(asset.path)) return true;
  return false;
}

export function draftKeysForMembers(
  members: FlatAsset[],
  blockedPaths: Set<string> = new Set(),
  blockedAssetIds: Set<string> = new Set()
): string[] {
  return members
    .filter((m) => !isAssetSessionBlocked(m, blockedPaths, blockedAssetIds))
    .map((m) => m.key);
}

function fileUid(absPath: string, length = 8): string {
  const h = crypto.createHash("sha256");
  const fd = fs.openSync(absPath, "r");
  try {
    const buf = Buffer.alloc(1024 * 1024);
    let n: number;
    while ((n = fs.readSync(fd, buf, 0, buf.length, null)) > 0) {
      h.update(buf.subarray(0, n));
    }
  } finally {
    fs.closeSync(fd);
  }
  return h.digest("hex").slice(0, length).toUpperCase();
}

function normalizeYear(raw: string): string {
  const s = String(raw || "").trim().toUpperCase();
  if (s === "XXXX") return "XXXX";
  if (/^\d{4}$/.test(s)) return s;
  throw new Error(`Jahr ungültig: ${raw} (YYYY oder XXXX)`);
}

function absMedia(root: string, rel: string): string {
  return path.isAbsolute(rel) ? rel : path.join(root, rel);
}

function relMedia(root: string, abs: string): string {
  return path.relative(root, abs).split(path.sep).join("/");
}

function moveFile(src: string, dest: string, log: string[]): void {
  if (path.resolve(src) === path.resolve(dest)) return;
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  if (fs.existsSync(dest)) {
    throw new Error(`Ziel existiert bereits: ${dest}`);
  }
  fs.renameSync(src, dest);
  log.push(`${path.basename(src)} → ${path.basename(dest)}`);
}

function rewriteAlsoOn(works: Work[], idMap: Record<string, string>): void {
  for (const w of works) {
    if (!w.also_on?.length) continue;
    w.also_on = w.also_on.map((id) => idMap[id] || id);
  }
}

export function groupAssets(req: GroupRequest): GroupResult {
  const keys = [...new Set(req.keys || [])];
  if (keys.length < 1) {
    throw new Error("Mindestens 1 Medium nötig");
  }
  if (!req.primary_key || !keys.includes(req.primary_key)) {
    throw new Error("primary_key muss in keys liegen");
  }
  const year = normalizeYear(req.year);

  const { catalog, path: catalogPath, dataRoot } = loadCatalog();
  const works = [...(catalog.works || [])];
  const byKey = new Map<string, { work: Work; member: MediaMember & { bucket: "stills" | "framed" | "videos" } }>();

  for (const work of works) {
    for (const mem of allMembers(work)) {
      if (!mem.path || !mem.asset_id) continue;
      byKey.set(flatAssetKey(work.work_id || "", mem.asset_id, mem.path), {
        work,
        member: mem,
      });
      // Legacy-Keys (ohne Path) nur setzen, wenn noch frei — alte Clients
      const legacy = `${work.work_id}::${mem.asset_id}`;
      if (!byKey.has(legacy)) {
        byKey.set(legacy, { work, member: mem });
      }
    }
  }

  const picked: Array<{ work: Work; member: MediaMember & { bucket: "stills" | "framed" | "videos" } }> = [];
  for (const key of keys) {
    const hit = byKey.get(key);
    if (!hit) throw new Error(`Asset nicht gefunden: ${key}`);
    picked.push(hit);
  }

  const primaryHit = byKey.get(req.primary_key)!;
  const primaryAbs = absMedia(dataRoot, primaryHit.member.path);
  if (!fs.existsSync(primaryAbs)) {
    throw new Error(`Primary-Datei fehlt: ${primaryHit.member.path}`);
  }

  const uid = fileUid(primaryAbs);
  let newId = `MH-${year}-${uid}`;
  const used = new Set(works.map((w) => w.work_id));
  let n = 0;
  while (used.has(newId) && !keys.some((k) => k.startsWith(`${newId}::`))) {
    n += 1;
    newId = `MH-${year}-${uid}${String(n).padStart(2, "0")}`;
  }

  const readyRoot = path.join(dataRoot, "work", "ready");
  fs.mkdirSync(readyRoot, { recursive: true });

  const renamed: string[] = [];
  const stills: MediaMember[] = [];
  const framed: MediaMember[] = [];
  const videos: MediaMember[] = [];

  const primaryFirst = [
    primaryHit,
    ...picked.filter((p) => p !== primaryHit),
  ];

  let stillIdx = 0;
  let videoIdx = 0;
  let framedIdx = 0;

  for (const { member } of primaryFirst) {
    const srcAbs = absMedia(dataRoot, member.path);
    if (!fs.existsSync(srcAbs)) {
      throw new Error(`Datei fehlt: ${member.path}`);
    }
    const ext = path.extname(srcAbs).toLowerCase() || ".jpg";
    const kind = kindOf(member, member.bucket);
    let assetId: string;
    if (kind === "video") {
      assetId = videoIdx === 0 ? newId : `${newId}__video${videoIdx}`;
      videoIdx += 1;
    } else if (kind === "framed") {
      assetId = framedIdx === 0 ? `${newId}__framed` : `${newId}__framed${framedIdx}`;
      framedIdx += 1;
    } else {
      assetId = stillIdx === 0 ? newId : `${newId}__v${stillIdx}`;
      stillIdx += 1;
    }
    const destAbs = path.join(readyRoot, `${assetId}${ext}`);
    moveFile(srcAbs, destAbs, renamed);
    const next: MediaMember = {
      asset_id: assetId,
      path: relMedia(dataRoot, destAbs),
      legacy_name: member.legacy_name || path.basename(member.path),
      role: kind === "video" ? "video" : kind === "framed" ? "framed" : stillIdx === 1 ? "frontal" : "still",
      variant_index: kind === "still" ? Math.max(0, stillIdx - 1) : kind === "video" ? Math.max(0, videoIdx - 1) : 0,
    };
    if (kind === "video") videos.push(next);
    else if (kind === "framed") framed.push(next);
    else stills.push(next);
  }

  // Preview rename if present
  const oldPreview = path.join(dataRoot, "derivatives", "preview", `${primaryHit.work.work_id}.jpg`);
  const newPreview = path.join(dataRoot, "derivatives", "preview", `${newId}.jpg`);
  if (fs.existsSync(oldPreview) && !fs.existsSync(newPreview)) {
    moveFile(oldPreview, newPreview, renamed);
  }

  const donor = primaryHit.work;
  const newWork: Work = {
    work_id: newId,
    catalog: {
      ...(donor.catalog || {}),
      title: (req.title || "").trim() || donor.catalog?.title || "",
      language: donor.catalog?.language || "de",
    },
    creation_year: {
      value: year === "XXXX" ? null : Number(year),
      source: "manual",
      confidence: 1,
      needs_review: year === "XXXX",
    },
    technique: donor.technique,
    also_on: donor.also_on ? [...donor.also_on] : [],
    capture: donor.capture,
    presentation: {
      ...(donor.presentation || {}),
      frontal_asset_id: stills[0]?.asset_id || null,
      status: stills[0] ? "ok" : donor.presentation?.status,
      source: "manual",
      needs_review: false,
      notes: "manuell gruppiert in Studio",
    },
    members: { stills, framed, videos },
    enrichment: {
      ...(donor.enrichment || {}),
      notes: [donor.enrichment?.notes, "manuell gruppiert (Studio /gruppieren)"]
        .filter(Boolean)
        .join("; "),
      year_needs_review: year === "XXXX",
    },
  };

  const removeKeys = new Set(keys);
  const touchedWorkIds = new Set(picked.map((p) => p.work.work_id));
  const idMap: Record<string, string> = {};
  for (const wid of touchedWorkIds) {
    if (wid !== newId) idMap[wid] = newId;
  }

  const nextWorks: Work[] = [];
  const removed_works: string[] = [];

  for (const work of works) {
    if (!touchedWorkIds.has(work.work_id)) {
      nextWorks.push(work);
      continue;
    }
    const wid = work.work_id || "";
    const keepStills = (work.members?.stills || []).filter(
      (m) =>
        !removeKeys.has(flatAssetKey(wid, m.asset_id, m.path)) &&
        !removeKeys.has(`${wid}::${m.asset_id}`)
    );
    const keepFramed = (work.members?.framed || []).filter(
      (m) =>
        !removeKeys.has(flatAssetKey(wid, m.asset_id, m.path)) &&
        !removeKeys.has(`${wid}::${m.asset_id}`)
    );
    const keepVideos = (work.members?.videos || []).filter(
      (m) =>
        !removeKeys.has(flatAssetKey(wid, m.asset_id, m.path)) &&
        !removeKeys.has(`${wid}::${m.asset_id}`)
    );
    const left = keepStills.length + keepFramed.length + keepVideos.length;
    if (left === 0) {
      removed_works.push(work.work_id);
      continue;
    }
    nextWorks.push({
      ...work,
      members: { stills: keepStills, framed: keepFramed, videos: keepVideos },
    });
  }

  nextWorks.push(newWork);
  rewriteAlsoOn(nextWorks, idMap);

  const asset_count = nextWorks.reduce((n, w) => n + memberCount(w), 0);
  const nextCatalog: CatalogFile = {
    ...catalog,
    updated_at: nowIso(),
    work_count: nextWorks.length,
    asset_count,
    works: nextWorks,
  };
  saveCatalog(nextCatalog, catalogPath);

  return { work_id: newId, renamed, removed_works, work: newWork };
}
