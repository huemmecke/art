import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { NextResponse } from "next/server";
import { resolveDataRoot } from "@/lib/paths";
import { videoSourceDir } from "@/lib/video-assign";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

function posterPath(root: string, originalName: string): string {
  const safe = originalName.replace(/[^A-Za-z0-9._-]+/g, "_");
  return path.join(root, "derivatives", "poster", `${safe}.jpg`);
}

function findVideo(root: string, originalName: string): string | null {
  const src = videoSourceDir();
  if (src) {
    const p = path.join(src, originalName);
    if (fs.existsSync(p)) return p;
  }
  const ready = path.join(root, "work", "ready", originalName);
  if (fs.existsSync(ready)) return ready;
  return null;
}

export async function GET(req: Request) {
  const url = new URL(req.url);
  const name = url.searchParams.get("name") || "";
  if (!name || name.includes("..") || name.includes("/") || name.includes("\\")) {
    return NextResponse.json({ error: "bad name" }, { status: 400 });
  }
  const root = resolveDataRoot();
  const dest = posterPath(root, name);
  if (fs.existsSync(dest) && fs.statSync(dest).size > 0) {
    const data = fs.readFileSync(dest);
    return new NextResponse(data, {
      headers: { "Content-Type": "image/jpeg", "Cache-Control": "private, max-age=600" },
    });
  }
  const video = findVideo(root, name);
  if (!video) return NextResponse.json({ error: "not found" }, { status: 404 });

  fs.mkdirSync(path.dirname(dest), { recursive: true });
  const ff = spawnSync(
    "ffmpeg",
    ["-y", "-ss", "0.2", "-i", video, "-frames:v", "1", "-vf", "scale=320:-2", dest],
    { encoding: "utf8" }
  );
  if (ff.status !== 0 || !fs.existsSync(dest)) {
    return NextResponse.json({ error: "poster failed" }, { status: 500 });
  }
  const data = fs.readFileSync(dest);
  return new NextResponse(data, {
    headers: { "Content-Type": "image/jpeg", "Cache-Control": "private, max-age=600" },
  });
}
