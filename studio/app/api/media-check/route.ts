import fs from "node:fs";
import path from "node:path";
import { NextResponse } from "next/server";
import { loadCatalog } from "@/lib/catalog";
import { flattenAssets } from "@/lib/group-works";
import { resolveMediaFile } from "@/lib/resolve-media";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  const { catalog, dataRoot, path: catalogPath } = loadCatalog();
  const assets = flattenAssets(catalog);
  const ready = path.join(dataRoot, "work", "ready");
  let readyCount = 0;
  try {
    readyCount = fs.existsSync(ready)
      ? fs.readdirSync(ready).filter((n) => !n.startsWith(".")).length
      : 0;
  } catch {
    readyCount = -1;
  }

  const sample = assets.slice(0, 12).map((a) => {
    const resolved = resolveMediaFile(dataRoot, a.path);
    return {
      work_id: a.work_id,
      path: a.path,
      kind: a.kind,
      resolved: resolved ? path.relative(dataRoot, resolved) : null,
      ok: Boolean(resolved),
    };
  });
  const ok = sample.filter((s) => s.ok).length;

  return NextResponse.json({
    data_root: dataRoot,
    catalog_path: catalogPath,
    asset_count: assets.length,
    ready_files: readyCount,
    sample_ok: ok,
    sample_total: sample.length,
    sample,
    hint:
      ok < sample.length
        ? "Pfade kaputt — python catalog/scripts/repair_catalog_media_paths.py"
        : "Media-Auflösung OK",
  });
}
