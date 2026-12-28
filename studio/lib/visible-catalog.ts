import fs from "node:fs";
import path from "node:path";
import { loadCatalog } from "@/lib/catalog";
import { isVideoPath, resolveWebStill } from "@/lib/preview-media";
import type { CatalogFile, MediaMember, Work } from "@/lib/types";

function listNames(dir: string): Set<string> {
  try {
    if (!fs.existsSync(dir)) return new Set();
    return new Set(fs.readdirSync(dir).filter((n) => n && !n.startsWith(".")));
  } catch {
    return new Set();
  }
}

function stemOf(filePath: string): string {
  return path.basename(filePath || "").replace(/\.[^.]+$/, "");
}

/** Nur Dateien, die nach dem Aussortieren noch da sind: WebP oder work/ready (flach). */
export function memberVisible(
  root: string,
  member: MediaMember,
  readyNames: Set<string>,
  videoNames: Set<string>,
  webNames: Set<string>
): boolean {
  const rel = member.path || "";
  const base = path.basename(rel);
  const stem = stemOf(rel);
  if (!stem) return false;
  if (isVideoPath(rel) || member.role === "video") {
    return readyNames.has(base) || videoNames.has(base);
  }
  if (/__kf\d+$/i.test(stem)) {
    return readyNames.has(base) || videoNames.has(base);
  }
  if (webNames.has(`${stem}.webp`) || webNames.has(`${stem.toUpperCase()}.webp`)) {
    return true;
  }
  if (resolveWebStill(root, rel)) return true;
  return readyNames.has(base);
}

export function filterWorksForDisplay(root: string, works: Work[]): Work[] {
  const readyNames = listNames(path.join(root, "work", "ready"));
  const videoNames = listNames(path.join(root, "work", "ready", "video"));
  const webNames = listNames(path.join(root, "derivatives", "web"));
  const out: Work[] = [];
  for (const work of works) {
    const members = work.members || {};
    const stills = (members.stills || []).filter((m) =>
      memberVisible(root, m, readyNames, videoNames, webNames)
    );
    const framed = (members.framed || []).filter((m) =>
      memberVisible(root, m, readyNames, videoNames, webNames)
    );
    const videos = (members.videos || []).filter((m) =>
      memberVisible(root, m, readyNames, videoNames, webNames)
    );
    if (!stills.length && !framed.length && !videos.length) continue;
    out.push({
      ...work,
      members: { ...members, stills, framed, videos },
    });
  }
  return out;
}

export function loadVisibleCatalog(): {
  catalog: CatalogFile;
  path: string;
  dataRoot: string;
} {
  const loaded = loadCatalog();
  const works = filterWorksForDisplay(loaded.dataRoot, loaded.catalog.works || []);
  let assetCount = 0;
  for (const work of works) {
    const m = work.members || {};
    assetCount += (m.stills || []).length + (m.framed || []).length + (m.videos || []).length;
  }
  return {
    ...loaded,
    catalog: {
      ...loaded.catalog,
      works,
      work_count: works.length,
      asset_count: assetCount,
    },
  };
}
