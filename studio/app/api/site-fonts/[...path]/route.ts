import fs from "node:fs";
import path from "node:path";
import { NextResponse } from "next/server";
import { assertInside, FONTS_DIR } from "@/lib/paths";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type Params = { params: Promise<{ path: string[] }> };

export async function GET(_req: Request, { params }: Params) {
  const parts = (await params).path || [];
  if (parts.some((p) => p.includes(".."))) {
    return NextResponse.json({ error: "bad path" }, { status: 400 });
  }
  const candidate = path.join(FONTS_DIR, ...parts);
  const safe = assertInside(FONTS_DIR, candidate);
  if (!safe || !fs.existsSync(safe) || !fs.statSync(safe).isFile()) {
    return NextResponse.json({ error: "not found" }, { status: 404 });
  }
  const data = fs.readFileSync(safe);
  return new NextResponse(data, {
    headers: {
      "Content-Type": "font/woff2",
      "Cache-Control": "public, max-age=31536000, immutable",
    },
  });
}
