import { NextResponse } from "next/server";
import { loadCatalog } from "@/lib/catalog";
import { flattenAssets } from "@/lib/group-works";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const { catalog, path: catalogPath, dataRoot } = loadCatalog();
    const assets = flattenAssets(catalog);
    return NextResponse.json({
      ok: true,
      data_root: dataRoot,
      catalog_path: catalogPath,
      count: assets.length,
      work_count: catalog.work_count ?? (catalog.works || []).length,
      assets,
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
