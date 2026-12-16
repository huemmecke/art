import fs from "node:fs";
import path from "node:path";
import { NextResponse } from "next/server";
import { resolveDataRoot } from "@/lib/paths";
import { resolveMediaFile } from "@/lib/resolve-media";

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

const VIDEO_EXTS = new Set([".mov", ".mp4", ".m4v"]);

function parseRange(rangeHeader: string | null, size: number): { start: number; end: number } | null {
  if (!rangeHeader || !rangeHeader.startsWith("bytes=")) return null;
  const part = rangeHeader.replace(/bytes=/, "").split(",")[0]?.trim();
  if (!part) return null;
  const [startRaw, endRaw] = part.split("-");
  let start = startRaw ? Number(startRaw) : NaN;
  let end = endRaw ? Number(endRaw) : NaN;
  if (Number.isNaN(start)) {
    if (Number.isNaN(end)) return null;
    start = Math.max(0, size - end);
    end = size - 1;
  } else if (Number.isNaN(end)) {
    end = size - 1;
  }
  if (start < 0 || end < start || start >= size) return null;
  end = Math.min(end, size - 1);
  return { start, end };
}

export async function GET(req: Request) {
  const url = new URL(req.url);
  const rel = url.searchParams.get("path") || "";
  if (!rel || rel.includes("..")) {
    return NextResponse.json({ error: "bad path" }, { status: 400 });
  }
  const root = resolveDataRoot();
  const safe = resolveMediaFile(root, rel);
  if (!safe) {
    return NextResponse.json(
      {
        error: "not found",
        data_root: root,
        path: rel,
        hint: "catalog-Pfad vs work/ready — python catalog/scripts/repair_catalog_media_paths.py",
      },
      { status: 404 }
    );
  }
  const ext = path.extname(safe).toLowerCase();
  const type = MIME[ext] || "application/octet-stream";
  const stat = fs.statSync(safe);
  const size = stat.size;
  const isVideo = VIDEO_EXTS.has(ext);
  const range = parseRange(req.headers.get("range"), size);

  if (isVideo || size > 2 * 1024 * 1024) {
    if (range) {
      const { start, end } = range;
      const chunkSize = end - start + 1;
      const stream = fs.createReadStream(safe, { start, end });
      return new NextResponse(stream as unknown as BodyInit, {
        status: 206,
        headers: {
          "Content-Type": type,
          "Content-Length": String(chunkSize),
          "Content-Range": `bytes ${start}-${end}/${size}`,
          "Accept-Ranges": "bytes",
          "Cache-Control": "private, max-age=120",
        },
      });
    }
    const stream = fs.createReadStream(safe);
    return new NextResponse(stream as unknown as BodyInit, {
      status: 200,
      headers: {
        "Content-Type": type,
        "Content-Length": String(size),
        "Accept-Ranges": "bytes",
        "Cache-Control": "private, max-age=120",
      },
    });
  }

  const data = fs.readFileSync(safe);
  return new NextResponse(data, {
    headers: {
      "Content-Type": type,
      "Content-Length": String(data.length),
      "Cache-Control": "private, max-age=120",
      "Accept-Ranges": "bytes",
    },
  });
}
