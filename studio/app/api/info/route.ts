import { NextResponse } from "next/server";
import {
  archiveProfileCandidates,
  loadArchiveProfile,
  resolveArchiveProfilePath,
} from "@/lib/archive-profile";
import {
  PLAN_PATH,
  STUDIO_ROOT,
  isDemoDataRoot,
  resolveCatalogPath,
  resolveDataRoot,
} from "@/lib/paths";
import fs from "node:fs";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  const dataRoot = resolveDataRoot();
  const catalogPath = resolveCatalogPath(dataRoot);
  const profilePath = resolveArchiveProfilePath();
  const profile = loadArchiveProfile();
  const catalogExists = fs.existsSync(catalogPath);
  let workCount = 0;
  let assetCount = 0;
  if (catalogExists) {
    try {
      // Nur Header lesen wenn möglich — volle Parse blockiert große Kataloge
      const st = fs.statSync(catalogPath);
      const headBytes = Math.min(st.size, 256 * 1024);
      const fd = fs.openSync(catalogPath, "r");
      const buf = Buffer.alloc(headBytes);
      fs.readSync(fd, buf, 0, headBytes, 0);
      fs.closeSync(fd);
      const head = buf.toString("utf8");
      const wm = head.match(/"work_count"\s*:\s*(\d+)/);
      const am = head.match(/"asset_count"\s*:\s*(\d+)/);
      if (wm) {
        workCount = Number(wm[1]);
        assetCount = am ? Number(am[1]) : 0;
      } else if (st.size < 8_000_000) {
        const raw = JSON.parse(fs.readFileSync(catalogPath, "utf8")) as {
          work_count?: number;
          asset_count?: number;
          works?: unknown[];
          assets?: unknown[];
        };
        workCount = Number(raw.work_count ?? raw.works?.length ?? 0);
        assetCount = Number(raw.asset_count ?? raw.assets?.length ?? 0);
      }
    } catch {
      /* ignore parse errors — catalog_exists still true */
    }
  }
  const previewDir = `${dataRoot}/derivatives/preview`;
  const webDir = `${dataRoot}/derivatives/web`;
  let previewCount = 0;
  let webCount = 0;
  try {
    if (fs.existsSync(previewDir)) {
      previewCount = fs
        .readdirSync(previewDir)
        .filter((n) => /\.(webp|jpe?g)$/i.test(n)).length;
    }
  } catch {
    /* ignore */
  }
  try {
    if (fs.existsSync(webDir)) {
      webCount = fs.readdirSync(webDir).filter((n) => /\.webp$/i.test(n)).length;
    }
  } catch {
    /* ignore */
  }
  const demo =
    process.env.STUDIO_DEMO === "1" ||
    process.env.STUDIO_DEMO === "true" ||
    isDemoDataRoot(dataRoot);
  return NextResponse.json({
    data_root: dataRoot,
    catalog_path: catalogPath,
    catalog_exists: catalogExists,
    work_count: workCount,
    asset_count: assetCount,
    preview_count: previewCount,
    web_count: webCount,
    web_dir: webDir,
    demo,
    plan_path: PLAN_PATH,
    studio_root: STUDIO_ROOT,
    archive_profile_path: profilePath,
    archive_profile_loaded: Boolean(profile),
    archive_profile_label: profile?.label || null,
    archive_profile_candidates: archiveProfileCandidates(),
  });
}
