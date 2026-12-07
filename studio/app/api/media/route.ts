import fs from "node:fs";
import path from "node:path";
import { NextResponse } from "next/server";
import { assertInside, resolveDataRoot } from "@/lib/paths";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const MIME: Record<string, string> = {
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".png": "image/png",
  ".webp": "image/webp",
  ".gif": "image/gif",
  ".heic": "image/heic",
  ".mov": "video/quicktime",
  ".mp4": "video/mp4",
  ".m4v": "video/x-m4v",
};

export async function GET(req: Request) {
  const url = new URL(req.url);
  const rel = url.searchParams.get("path") || "";
  if (!rel || rel.includes("..")) {
    return NextResponse.json({ error: "bad path" }, { status: 400 });
  }
  const root = resolveDataRoot();
  const candidate = path.isAbsolute(rel) ? rel : path.join(root, rel);
  const safe = assertInside(root, candidate);
  if (!safe || !fs.existsSync(safe) || !fs.statSync(safe).isFile()) {
    return NextResponse.json({ error: "not found" }, { status: 404 });
  }
  const ext = path.extname(safe).toLowerCase();
  const type = MIME[ext] || "application/octet-stream";
  const data = fs.readFileSync(safe);
  return new NextResponse(data, {
    headers: {
      "Content-Type": type,
      "Cache-Control": "private, max-age=60",
    },
  });
}
