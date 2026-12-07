import { NextResponse } from "next/server";
import { PLAN_PATH, STUDIO_ROOT, resolveCatalogPath, resolveDataRoot } from "@/lib/paths";
import fs from "node:fs";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  const dataRoot = resolveDataRoot();
  const catalogPath = resolveCatalogPath(dataRoot);
  return NextResponse.json({
    data_root: dataRoot,
    catalog_path: catalogPath,
    catalog_exists: fs.existsSync(catalogPath),
    plan_path: PLAN_PATH,
    studio_root: STUDIO_ROOT,
  });
}
