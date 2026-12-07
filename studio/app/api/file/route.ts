import fs from "node:fs";
import path from "node:path";
import { NextResponse } from "next/server";
import { assertInside, REPO_ROOT } from "@/lib/paths";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(req: Request) {
  const url = new URL(req.url);
  const rel = url.searchParams.get("path") || "";
  if (!rel || rel.includes("..")) {
    return NextResponse.json({ error: "bad path" }, { status: 400 });
  }
  const safe = assertInside(REPO_ROOT, path.join(REPO_ROOT, rel));
  if (!safe || !fs.existsSync(safe) || !fs.statSync(safe).isFile()) {
    return NextResponse.json({ error: "not found" }, { status: 404 });
  }
  const data = fs.readFileSync(safe);
  const ext = path.extname(safe).toLowerCase();
  const type = ext === ".md" ? "text/markdown; charset=utf-8" : "text/plain; charset=utf-8";
  return new NextResponse(data, {
    headers: { "Content-Type": type, "Cache-Control": "no-store" },
  });
}
