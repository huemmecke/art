import { NextResponse } from "next/server";
import { loadVisibleCatalog } from "@/lib/visible-catalog";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  const { catalog, path } = loadVisibleCatalog();
  return NextResponse.json({
    path,
    work_count: catalog.work_count || (catalog.works || []).length,
    works: catalog.works || [],
  });
}
