import fs from "node:fs";
import path from "node:path";
import { NextResponse } from "next/server";
import { assertInside, REPO_ROOT, REPORTS_DIR, TICKETS_DIR } from "@/lib/paths";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/** Only markdown under catalog reports + board tickets. */
const ALLOWED_ROOTS = [REPORTS_DIR, TICKETS_DIR];
const ALLOWED_EXT = new Set([".md"]);

function resolveAllowedFile(rel: string): string | null {
  if (!rel || path.isAbsolute(rel) || rel.includes("\0")) return null;
  const parts = rel.replace(/\\/g, "/").split("/").filter(Boolean);
  if (parts.some((p) => p === ".." || p === ".")) return null;

  const candidate = path.resolve(REPO_ROOT, ...parts);
  for (const root of ALLOWED_ROOTS) {
    const safe = assertInside(root, candidate);
    if (!safe) continue;
    if (!ALLOWED_EXT.has(path.extname(safe).toLowerCase())) return null;
    if (!fs.existsSync(safe) || !fs.statSync(safe).isFile()) return null;
    return safe;
  }
  return null;
}

export async function GET(req: Request) {
  const url = new URL(req.url);
  const rel = url.searchParams.get("path") || "";
  const safe = resolveAllowedFile(rel);
  if (!safe) {
    return NextResponse.json({ error: "not found" }, { status: 404 });
  }
  const data = fs.readFileSync(safe);
  return new NextResponse(data, {
    headers: {
      "Content-Type": "text/markdown; charset=utf-8",
      "Cache-Control": "no-store",
    },
  });
}
