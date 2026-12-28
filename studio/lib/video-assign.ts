import fs from "node:fs";
import path from "node:path";
import { loadCatalog, saveCatalog } from "@/lib/catalog";
import { resolveWebStill } from "@/lib/preview-media";
import { filterWorksForDisplay } from "@/lib/visible-catalog";
import { resolveDataRoot } from "@/lib/paths";
import type { MediaMember, Work } from "@/lib/types";

const VIDEO_RE = /\.(mov|mp4|m4v)$/i;

export type VideoItem = {
  key: string;
  original_name: string;
  path: string;
  abs_path: string;
  assigned_work_id: string | null;
  asset_id: string | null;
};

export type ImageGroup = {
  work_id: string;
  year: string;
  title: string;
  stills: Array<{
    key: string;
    asset_id: string;
    path: string;
    legacy_name: string;
  }>;
};

export type ImageItem = {
  key: string;
  original_name: string;
  path: string;
  asset_id: string;
  assigned_group_id: string | null;
};

export type VideoBoard = {
  data_root: string;
  video_source: string | null;
  image_source: string | null;
  groups: ImageGroup[];
  videos: VideoItem[];
  images: ImageItem[];
  assigned_count: number;
  open_count: number;
};

type ImageMembershipFile = {
  updated_at?: string;
  /** original_name → group id, or null if taken out of every group */
  membership: Record<string, string | null>;
};

type AssignmentFile = {
  updated_at?: string;
  assignments: Record<
    string,
    { work_id: string; asset_id: string; path: string; original_name: string }
  >;
};

function nowIso(): string {
  return new Date().toISOString().replace(/\.\d{3}Z$/, "+00:00");
}

function existingDir(candidates: Array<string | undefined>): string | null {
  for (const c of candidates) {
    if (!c) continue;
    try {
      if (fs.existsSync(c) && fs.statSync(c).isDirectory()) return c;
    } catch {
      /* ignore */
    }
  }
  return null;
}

export function videoSourceDir(): string | null {
  return existingDir([
    process.env.CATALOG_VIDEO_SOURCE,
    process.env.VIDEO_MP4_DIR,
    "/Users/martinhuemmecke/Desktop/art/video_mp4",
  ]);
}

export function imageSourceDir(): string | null {
  return existingDir([
    process.env.CATALOG_IMAGE_SOURCE,
    process.env.BILDER_JPG_DIR,
    "/Users/martinhuemmecke/Desktop/art/bilder_jpg",
  ]);
}

const IMAGE_RE = /\.(jpe?g|png|webp|heic|heif|tif{1,2})$/i;
const VARIANT_RE = /^(.+?)(?:\s*\((\d+)\)|__(v?\d+))$/i;

/** Dateiname-Gruppe: IMG_0614 + Varianten gehören zusammen, IMG_0615 nicht. */
export function filenameGroupKey(fileName: string): string {
  const stem = fileName.replace(/\.[^.]+$/, "").trim();
  const framed = stem.toLowerCase().endsWith("_framed");
  let base = framed ? stem.slice(0, -"_framed".length) : stem;
  const m = VARIANT_RE.exec(base);
  if (m?.[1]) base = m[1].trim();
  return base || stem;
}

function assignmentPath(root: string): string {
  return path.join(root, "studio", "video-assignments.json");
}

export function loadAssignments(root: string): AssignmentFile {
  const p = assignmentPath(root);
  if (!fs.existsSync(p)) return { assignments: {} };
  try {
    const raw = JSON.parse(fs.readFileSync(p, "utf8")) as AssignmentFile;
    return { assignments: raw.assignments || {}, updated_at: raw.updated_at };
  } catch {
    return { assignments: {} };
  }
}

function saveAssignments(root: string, data: AssignmentFile): void {
  const p = assignmentPath(root);
  fs.mkdirSync(path.dirname(p), { recursive: true });
  const next = { ...data, updated_at: nowIso() };
  fs.writeFileSync(p, `${JSON.stringify(next, null, 2)}\n`, "utf8");
}

function imageMembershipPath(root: string): string {
  return path.join(root, "studio", "image-groups.json");
}

export function loadImageMembership(root: string): ImageMembershipFile {
  const p = imageMembershipPath(root);
  if (!fs.existsSync(p)) return { membership: {} };
  try {
    const raw = JSON.parse(fs.readFileSync(p, "utf8")) as ImageMembershipFile;
    return { membership: raw.membership || {}, updated_at: raw.updated_at };
  } catch {
    return { membership: {} };
  }
}

function saveImageMembership(root: string, data: ImageMembershipFile): void {
  const p = imageMembershipPath(root);
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(
    p,
    `${JSON.stringify({ ...data, updated_at: nowIso() }, null, 2)}\n`,
    "utf8"
  );
}

export function effectiveImageGroup(
  originalName: string,
  membership: Record<string, string | null>
): string | null {
  if (Object.prototype.hasOwnProperty.call(membership, originalName)) {
    return membership[originalName];
  }
  return filenameGroupKey(originalName);
}

function listDirVideos(dir: string): string[] {
  if (!fs.existsSync(dir)) return [];
  return fs
    .readdirSync(dir)
    .filter((n) => n && !n.startsWith(".") && VIDEO_RE.test(n))
    .sort((a, b) => a.localeCompare(b, "en"));
}

function findReadyVideo(root: string, originalName: string, legacyHints: string[]): string | null {
  const dirs = [path.join(root, "work", "ready", "video"), path.join(root, "work", "ready")];
  const want = new Set(
    [originalName, ...legacyHints].map((s) => s.toLowerCase()).filter(Boolean)
  );
  const stem = originalName.replace(/\.[^.]+$/, "").toLowerCase();
  for (const ready of dirs) {
    if (!fs.existsSync(ready)) continue;
    for (const name of fs.readdirSync(ready)) {
      if (!VIDEO_RE.test(name)) continue;
      if (want.has(name.toLowerCase())) return path.join(ready, name);
      if (name.toLowerCase().startsWith(stem)) return path.join(ready, name);
    }
  }
  return null;
}

function webDisplayPath(root: string, memberPath: string): string {
  const web = resolveWebStill(root, memberPath);
  if (!web) return memberPath;
  return path.relative(root, web).split(path.sep).join("/");
}

function isKeyframeMember(member: MediaMember): boolean {
  const rel = member.path || "";
  return member.role === "keyframe" || /__kf\d+/i.test(path.basename(rel));
}

function catalogVideoIndex(works: Work[]): Map<string, { work: Work; member: MediaMember }> {
  const map = new Map<string, { work: Work; member: MediaMember }>();
  for (const work of works) {
    for (const m of work.members?.videos || []) {
      const names = [m.legacy_name, path.basename(m.path || ""), m.asset_id].filter(
        Boolean
      ) as string[];
      for (const n of names) map.set(n.toLowerCase(), { work, member: m });
    }
  }
  return map;
}

type StillRef = {
  legacy_name: string;
  path: string;
  asset_id: string;
  work_id: string;
  year: string;
  title: string;
};

function catalogStillIndex(works: Work[]): Map<string, StillRef> {
  const map = new Map<string, StillRef>();
  for (const work of works) {
    const wid = work.work_id || "";
    const year = work.creation_year?.value != null ? String(work.creation_year.value) : "";
    const title = work.catalog?.title || "";
    for (const m of [...(work.members?.stills || []), ...(work.members?.framed || [])]) {
      if (!m.path || VIDEO_RE.test(m.path)) continue;
      const legacy = m.legacy_name || path.basename(m.path);
      const ref: StillRef = {
        legacy_name: legacy,
        path: m.path,
        asset_id: m.asset_id || legacy,
        work_id: wid,
        year,
        title,
      };
      map.set(legacy.toLowerCase(), ref);
      map.set(path.basename(m.path).toLowerCase(), ref);
    }
  }
  return map;
}

function listDirImages(dir: string): string[] {
  if (!fs.existsSync(dir)) return [];
  return fs
    .readdirSync(dir)
    .filter((n) => n && !n.startsWith(".") && IMAGE_RE.test(n))
    .sort((a, b) => a.localeCompare(b, "en"));
}

/** Gruppen aus Original-Dateinamen (bilder_jpg), nicht aus vermischten Katalog-Werken. */
export function buildImageGroupsFromNames(
  names: string[],
  lookup: Map<string, StillRef> = new Map()
): ImageGroup[] {
  const buckets = new Map<string, ImageGroup>();
  for (const name of names) {
    const key = filenameGroupKey(name);
    const hit = lookup.get(name.toLowerCase());
    let g = buckets.get(key);
    if (!g) {
      g = {
        work_id: key,
        year: hit?.year || "",
        title: hit?.title || key,
        stills: [],
      };
      buckets.set(key, g);
    }
    g.stills.push({
      key: `${key}::${name}`,
      asset_id: hit?.asset_id || name,
      path: hit?.path || name,
      legacy_name: name,
    });
  }
  const groups = [...buckets.values()];
  for (const g of groups) {
    g.stills.sort((a, b) => a.legacy_name.localeCompare(b.legacy_name, "en"));
  }
  groups.sort((a, b) => {
    const d = b.stills.length - a.stills.length;
    if (d) return d;
    return a.work_id.localeCompare(b.work_id, "en");
  });
  return groups;
}

export function buildImageGroups(works: Work[]): ImageGroup[] {
  const lookup = catalogStillIndex(works);
  const names = [...new Set([...lookup.values()].map((s) => s.legacy_name))];
  return buildImageGroupsFromNames(names, lookup);
}

export function loadVideoBoard(): VideoBoard {
  const root = resolveDataRoot();
  const { catalog } = loadCatalog();
  const works = filterWorksForDisplay(root, catalog.works || []);
  const assigns = loadAssignments(root);
  const source = videoSourceDir();
  const images = imageSourceDir();
  const byLegacy = catalogVideoIndex(works);
  const membership = loadImageMembership(root).membership;
  const imageItems: ImageItem[] = [];
  const groupMap = new Map<string, ImageGroup>();
  for (const work of works) {
    const wid = work.work_id || "";
    if (!wid) continue;
    const year = work.creation_year?.value != null ? String(work.creation_year.value) : "";
    const title = work.catalog?.title || wid;
    groupMap.set(wid, { work_id: wid, year, title, stills: [] });
  }
  for (const work of works) {
    const wid = work.work_id || "";
    if (!wid) continue;
    for (const m of [...(work.members?.stills || []), ...(work.members?.framed || [])]) {
      if (!m.path || VIDEO_RE.test(m.path) || isKeyframeMember(m)) continue;
      const display = webDisplayPath(root, m.path);
      const legacy = m.legacy_name || path.basename(m.path);
      const key = `${wid}::${m.asset_id || legacy}::${m.path}`;
      const assigned = Object.prototype.hasOwnProperty.call(membership, key)
        ? membership[key]
        : Object.prototype.hasOwnProperty.call(membership, legacy)
          ? membership[legacy]
          : wid;
      const still = {
        key,
        asset_id: m.asset_id || legacy,
        path: display,
        legacy_name: legacy,
      };
      imageItems.push({
        key,
        original_name: legacy,
        path: display,
        asset_id: m.asset_id || legacy,
        assigned_group_id: assigned,
      });
      if (assigned && groupMap.has(assigned)) {
        groupMap.get(assigned)!.stills.push(still);
      } else if (assigned && !groupMap.has(assigned)) {
        groupMap.set(assigned, {
          work_id: assigned,
          year: "",
          title: assigned,
          stills: [still],
        });
      }
    }
  }
  const groups = [...groupMap.values()].filter((g) => g.stills.length > 0);
  for (const g of groups) {
    g.stills.sort((a, b) => a.legacy_name.localeCompare(b.legacy_name, "en"));
  }
  groups.sort((a, b) => a.work_id.localeCompare(b.work_id, "en"));

  const names = new Set<string>();
  if (source) {
    for (const n of listDirVideos(source)) names.add(n);
  }
  // Fallback: Katalog-Videos / ready, falls Desktop-Ordner fehlt
  if (!names.size) {
    for (const work of works) {
      for (const m of work.members?.videos || []) {
        names.add(m.legacy_name || path.basename(m.path || m.asset_id));
      }
    }
    const ready = path.join(root, "work", "ready");
    for (const n of listDirVideos(ready)) names.add(n);
  }

  const videos: VideoItem[] = [];
  for (const original of [...names].sort((a, b) => a.localeCompare(b, "en"))) {
    const assigned = assigns.assignments[original] || null;
    const hit = byLegacy.get(original.toLowerCase());
    const readyAbs = findReadyVideo(root, original, hit ? [hit.member.legacy_name || ""] : []);
    const sourceAbs = source ? path.join(source, original) : null;
    const abs =
      (assigned?.path && fs.existsSync(path.join(root, assigned.path))
        ? path.join(root, assigned.path)
        : null) ||
      readyAbs ||
      (hit?.member.path
        ? path.isAbsolute(hit.member.path)
          ? hit.member.path
          : path.join(root, hit.member.path)
        : null) ||
      (sourceAbs && fs.existsSync(sourceAbs) ? sourceAbs : null);

    if (!abs || !fs.existsSync(abs)) continue;

    const rel = abs.startsWith(root + path.sep)
      ? path.relative(root, abs).split(path.sep).join("/")
      : abs;

    videos.push({
      key: original,
      original_name: original,
      path: rel,
      abs_path: abs,
      assigned_work_id: assigned?.work_id || null,
      asset_id: assigned?.asset_id || null,
    });
  }

  const open = videos.filter((v) => !v.assigned_work_id);
  return {
    data_root: root,
    video_source: source,
    image_source: images,
    groups,
    videos,
    images: imageItems,
    assigned_count: videos.length - open.length,
    open_count: open.length,
  };
}

export function setImageMembership(names: string[], groupId: string | null): void {
  const root = resolveDataRoot();
  const data = loadImageMembership(root);
  for (const name of names) {
    const n = String(name || "").trim();
    if (!n) continue;
    data.membership[n] = groupId;
  }
  saveImageMembership(root, data);
}

function nextVideoAssetId(work: Work): string {
  const wid = work.work_id;
  const existing = work.members?.videos || [];
  if (!existing.length) return wid;
  let n = 1;
  const used = new Set(existing.map((v) => v.asset_id));
  while (used.has(`${wid}__video${n}`)) n += 1;
  return `${wid}__video${n}`;
}

function detachVideoFromWorks(works: Work[], originalName: string, absPath: string): void {
  const base = path.basename(absPath).toLowerCase();
  const orig = originalName.toLowerCase();
  for (const work of works) {
    const vids = work.members?.videos || [];
    if (!vids.length) continue;
    work.members = work.members || {};
    work.members.videos = vids.filter((m) => {
      const leg = (m.legacy_name || "").toLowerCase();
      const bn = path.basename(m.path || "").toLowerCase();
      return leg !== orig && bn !== base && bn !== orig;
    });
  }
}

export type AssignRequest = {
  work_id: string;
  original_names: string[];
};

export type AssignResult = {
  work_id: string;
  assigned: Array<{ original_name: string; asset_id: string; path: string }>;
};

function resolveWorkForGroup(works: Work[], groupId: string, root: string): Work | null {
  const direct = works.find((w) => w.work_id === groupId);
  if (direct) return direct;
  const images = imageSourceDir();
  const names = images
    ? listDirImages(images).filter((n) => filenameGroupKey(n) === groupId)
    : [];
  const lookup = catalogStillIndex(works);
  const votes = new Map<string, number>();
  const consider = names.length
    ? names
    : [...lookup.values()]
        .filter((s) => filenameGroupKey(s.legacy_name) === groupId)
        .map((s) => s.legacy_name);
  for (const name of consider) {
    const hit = lookup.get(name.toLowerCase());
    if (!hit?.work_id) continue;
    votes.set(hit.work_id, (votes.get(hit.work_id) || 0) + 1);
  }
  let best: string | null = null;
  let bestN = 0;
  for (const [wid, n] of votes) {
    if (n > bestN) {
      best = wid;
      bestN = n;
    }
  }
  void root;
  return best ? works.find((w) => w.work_id === best) || null : null;
}

function resolveVideoAbs(
  root: string,
  originalName: string,
  works: Work[]
): string | null {
  const source = videoSourceDir();
  if (source) {
    const p = path.join(source, originalName);
    if (fs.existsSync(p)) return p;
  }
  const byLegacy = catalogVideoIndex(works);
  const hit = byLegacy.get(originalName.toLowerCase());
  if (hit?.member.path) {
    const abs = path.isAbsolute(hit.member.path)
      ? hit.member.path
      : path.join(root, hit.member.path);
    if (fs.existsSync(abs)) return abs;
  }
  return findReadyVideo(root, originalName, []);
}

export function assignVideosToGroup(req: AssignRequest): AssignResult {
  const names = [...new Set((req.original_names || []).map((s) => String(s).trim()).filter(Boolean))];
  if (!req.work_id) throw new Error("work_id fehlt");
  if (!names.length) throw new Error("Keine Videos gewählt");

  const root = resolveDataRoot();
  const { catalog, path: catalogPath } = loadCatalog();
  const works = [...(catalog.works || [])];
  const work = resolveWorkForGroup(works, req.work_id, root);
  if (!work) throw new Error(`Bildgruppe nicht gefunden: ${req.work_id}`);
  const hasImage =
    (work.members?.stills || []).length + (work.members?.framed || []).length > 0;
  if (!hasImage) throw new Error("Zielgruppe hat keine Bilder");

  const readyRoot = path.join(root, "work", "ready");
  fs.mkdirSync(readyRoot, { recursive: true });
  const assigns = loadAssignments(root);
  const assigned: AssignResult["assigned"] = [];

  for (const original of names) {
    if (assigns.assignments[original]) {
      throw new Error(`Schon zugewiesen: ${original}`);
    }
    const srcAbs = resolveVideoAbs(root, original, works);
    if (!srcAbs) throw new Error(`Video nicht gefunden: ${original}`);

    detachVideoFromWorks(works, original, srcAbs);

    const assetId = nextVideoAssetId(work);
    const ext = path.extname(srcAbs).toLowerCase() || ".mp4";
    const destAbs = path.join(readyRoot, `${assetId}${ext}`);
    if (path.resolve(srcAbs) !== path.resolve(destAbs)) {
      if (fs.existsSync(destAbs)) {
        throw new Error(`Ziel existiert bereits: ${destAbs}`);
      }
      // Original auf Desktop behalten: kopieren. Ready-Datei umbenennen.
      const sourceDir = videoSourceDir();
      const fromDesktop =
        sourceDir && path.resolve(srcAbs).startsWith(path.resolve(sourceDir) + path.sep);
      if (fromDesktop) fs.copyFileSync(srcAbs, destAbs);
      else fs.renameSync(srcAbs, destAbs);
    }

    const rel = path.relative(root, destAbs).split(path.sep).join("/");
    work.members = work.members || {};
    work.members.videos = [
      ...(work.members.videos || []),
      {
        asset_id: assetId,
        path: rel,
        legacy_name: original,
        role: "video",
        variant_index: (work.members.videos || []).length,
      },
    ];
    assigns.assignments[original] = {
      work_id: work.work_id,
      asset_id: assetId,
      path: rel,
      original_name: original,
    };
    assigned.push({ original_name: original, asset_id: assetId, path: rel });
  }

  // Leere Video-only-Werke entfernen
  const nextWorks = works.filter((w) => {
    const n =
      (w.members?.stills || []).length +
      (w.members?.framed || []).length +
      (w.members?.videos || []).length;
    return n > 0;
  });

  const asset_count = nextWorks.reduce((n, w) => {
    const m = w.members || {};
    return n + (m.stills || []).length + (m.framed || []).length + (m.videos || []).length;
  }, 0);

  saveCatalog(
    {
      ...catalog,
      updated_at: nowIso(),
      work_count: nextWorks.length,
      asset_count,
      works: nextWorks,
    },
    catalogPath
  );
  saveAssignments(root, assigns);

  return { work_id: work.work_id, assigned };
}