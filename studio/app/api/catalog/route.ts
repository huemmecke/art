import { NextResponse } from "next/server";
import { loadCatalog } from "@/lib/catalog";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  const { catalog, path } = loadCatalog();
  return NextResponse.json({
    path,
    work_count: catalog.work_count || (catalog.works || []).length,
    works: catalog.works || [],
  });
}
