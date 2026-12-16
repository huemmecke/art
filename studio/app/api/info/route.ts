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
      const raw = JSON.parse(fs.readFileSync(catalogPath, "utf8")) as {
        work_count?: number;
        asset_count?: number;
        works?: unknown[];
        assets?: unknown[];
      };
      workCount = Number(raw.work_count ?? raw.works?.length ?? 0);
      assetCount = Number(raw.asset_count ?? raw.assets?.length ?? 0);
    } catch {
      /* ignore parse errors — catalog_exists still true */
    }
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
    demo,
    plan_path: PLAN_PATH,
    studio_root: STUDIO_ROOT,
    archive_profile_path: profilePath,
    archive_profile_loaded: Boolean(profile),
    archive_profile_label: profile?.label || null,
    archive_profile_candidates: archiveProfileCandidates(),
  });
}
