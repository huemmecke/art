import fs from "node:fs";
import path from "node:path";
import { loadCatalog, saveCatalog } from "@/lib/catalog";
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

export type VideoBoard = {
  data_root: string;
  video_source: string | null;
  groups: ImageGroup[];
  videos: VideoItem[];
  assigned_count: number;
  open_count: number;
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

export function videoSourceDir(): string | null {
  const env = process.env.CATALOG_VIDEO_SOURCE || process.env.VIDEO_MP4_DIR;
  const candidates = [
    env,
    "/Users/martinhuemmecke/Desktop/art/video_mp4",
  ].filter(Boolean) as string[];
  for (const c of candidates) {
    try {
      if (fs.existsSync(c) && fs.statSync(c).isDirectory()) return c;
    } catch {
      /* ignore */
    }
  }
  return null;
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

function listDirVideos(dir: string): string[] {
  if (!fs.existsSync(dir)) return [];
  return fs
    .readdirSync(dir)
    .filter((n) => n && !n.startsWith(".") && VIDEO_RE.test(n))
    .sort((a, b) => a.localeCompare(b, "en"));
}

function findReadyVideo(root: string, originalName: string, legacyHints: string[]): string | null {
  const ready = path.join(root, "work", "ready");
  if (!fs.existsSync(ready)) return null;
  const want = new Set(
    [originalName, ...legacyHints].map((s) => s.toLowerCase()).filter(Boolean)
  );
  const stem = originalName.replace(/\.[^.]+$/, "").toLowerCase();
  for (const name of fs.readdirSync(ready)) {
    if (!VIDEO_RE.test(name)) continue;
    if (want.has(name.toLowerCase())) return path.join(ready, name);
    if (name.toLowerCase().startsWith(stem)) return path.join(ready, name);
  }
  return null;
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

export function buildImageGroups(works: Work[]): ImageGroup[] {
  const groups: ImageGroup[] = [];
  for (const work of works) {
    const wid = work.work_id || "";
    if (!wid) continue;
    const stills = [...(work.members?.stills || []), ...(work.members?.framed || [])]
      .filter((m) => m.path && m.asset_id && !VIDEO_RE.test(m.path))
      .map((m) => ({
        key: `${wid}::${m.asset_id}::${m.path}`,
        asset_id: m.asset_id,
        path: m.path,
        legacy_name: m.legacy_name || path.basename(m.path),
      }));
    if (!stills.length) continue;
    groups.push({
      work_id: wid,
      year: work.creation_year?.value != null ? String(work.creation_year.value) : "",
      title: work.catalog?.title || "",
      stills,
    });
  }
  groups.sort((a, b) => {
    const d = b.stills.length - a.stills.length;
    if (d) return d;
    return a.work_id.localeCompare(b.work_id, "en");
  });
  return groups;
}

export function loadVideoBoard(): VideoBoard {
  const root = resolveDataRoot();
  const { catalog } = loadCatalog();
  const works = catalog.works || [];
  const assigns = loadAssignments(root);
  const source = videoSourceDir();
  const byLegacy = catalogVideoIndex(works);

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
    groups: buildImageGroups(works),
    videos: open,
    assigned_count: videos.length - open.length,
    open_count: open.length,
  };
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
  const work = works.find((w) => w.work_id === req.work_id);
  if (!work) throw new Error(`Werk nicht gefunden: ${req.work_id}`);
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