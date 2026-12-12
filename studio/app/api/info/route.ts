import { NextResponse } from "next/server";
import {
  archiveProfileCandidates,
  loadArchiveProfile,
  resolveArchiveProfilePath,
} from "@/lib/archive-profile";
import { PLAN_PATH, STUDIO_ROOT, resolveCatalogPath, resolveDataRoot } from "@/lib/paths";
import fs from "node:fs";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  const dataRoot = resolveDataRoot();
  const catalogPath = resolveCatalogPath(dataRoot);
  const profilePath = resolveArchiveProfilePath();
  const profile = loadArchiveProfile();
  return NextResponse.json({
    data_root: dataRoot,
    catalog_path: catalogPath,
    catalog_exists: fs.existsSync(catalogPath),
    plan_path: PLAN_PATH,
    studio_root: STUDIO_ROOT,
    archive_profile_path: profilePath,
    archive_profile_loaded: Boolean(profile),
    archive_profile_label: profile?.label || null,
    archive_profile_candidates: archiveProfileCandidates(),
  });
}
