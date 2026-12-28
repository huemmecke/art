import fs from "node:fs";
import path from "node:path";
import { NextResponse } from "next/server";
import { resolveDataRoot } from "@/lib/paths";
import {
  isVideoPath,
  resolveAssetThumb,
  resolvePreviewThumb,
  resolveWebStill,
} from "@/lib/preview-media";
import { resolveMediaFile } from "@/lib/resolve-media";
import { imageSourceDir, videoSourceDir } from "@/lib/video-assign";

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
const STREAM_AFTER = 512 * 1024;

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

function streamFile(
  file: string,
  type: string,
  size: number,
  range: { start: number; end: number } | null,
  cache: string
) {
  if (range) {
    const { start, end } = range;
    const chunkSize = end - start + 1;
    const stream = fs.createReadStream(file, { start, end });
    return new NextResponse(stream as unknown as BodyInit, {
      status: 206,
      headers: {
        "Content-Type": type,
        "Content-Length": String(chunkSize),
        "Content-Range": `bytes ${start}-${end}/${size}`,
        "Accept-Ranges": "bytes",
        "Cache-Control": cache,
      },
    });
  }
  const stream = fs.createReadStream(file);
  return new NextResponse(stream as unknown as BodyInit, {
    status: 200,
    headers: {
      "Content-Type": type,
      "Content-Length": String(size),
      "Accept-Ranges": "bytes",
      "Cache-Control": cache,
    },
  });
}

export async function GET(req: Request) {
  const url = new URL(req.url);
  const rel = url.searchParams.get("path") || "";
  const wantThumb = url.searchParams.get("thumb") === "1";
  const wantOriginal = url.searchParams.get("original") === "1";
  if (!rel || rel.includes("..")) {
    return NextResponse.json({ error: "bad path" }, { status: 400 });
  }
  const root = resolveDataRoot();

  // Original-Videos vom Desktop (video_mp4) für die Zuweisungs-UI
  if (path.isAbsolute(rel)) {
    const abs = path.resolve(rel);
    const allowed = [videoSourceDir(), imageSourceDir()].filter(Boolean) as string[];
    const okRoot = allowed.some((src) => abs.startsWith(path.resolve(src) + path.sep));
    if (
      okRoot &&
      fs.existsSync(abs) &&
      fs.statSync(abs).isFile()
    ) {
      const ext = path.extname(abs).toLowerCase();
      const type = MIME[ext] || "application/octet-stream";
      const size = fs.statSync(abs).size;
      if (wantThumb && /\.(mov|mp4|m4v)$/i.test(abs)) {
        return new NextResponse(null, { status: 204 });
      }
      if (!wantOriginal && !/\.(mov|mp4|m4v)$/i.test(abs)) {
        const web = resolveWebStill(root, abs);
        if (web) {
          const webSize = fs.statSync(web).size;
          return streamFile(web, "image/webp", webSize, null, "private, max-age=600");
        }
      }
      return streamFile(abs, type, size, parseRange(req.headers.get("range"), size), "private, max-age=60");
    }
    return NextResponse.json({ error: "bad path" }, { status: 400 });
  }

  // Thumbs: nie Work-Preview für einzelne Assets (sonst sehen __v3/__video1 identisch aus)
  if (wantThumb) {
    const assetId = url.searchParams.get("asset") || "";
    const perAsset = resolveAssetThumb(root, assetId, rel);
    if (perAsset) {
      const type = MIME[path.extname(perAsset).toLowerCase()] || "image/webp";
      const size = fs.statSync(perAsset).size;
      return streamFile(perAsset, type, size, null, "private, max-age=600");
    }
    if (assetId) {
      // Gruppen-Mitglied: eigenes Medium oder 204 — kein shared work preview
      if (isVideoPath(rel)) {
        return new NextResponse(null, { status: 204 });
      }
      // Still ohne thumb/{asset}.webp → unten echte Datei streamen
    } else {
      const workPrev = resolvePreviewThumb(root, rel);
      if (workPrev) {
        const type = MIME[path.extname(workPrev).toLowerCase()] || "image/webp";
        const size = fs.statSync(workPrev).size;
        return streamFile(workPrev, type, size, null, "private, max-age=600");
      }
      if (isVideoPath(rel)) {
        return new NextResponse(null, { status: 204 });
      }
    }
  }

  // Werkverzeichnis-UI: WebP der Fotos, Originale nur mit original=1
  if (!wantOriginal && !isVideoPath(rel)) {
    const web = resolveWebStill(root, rel);
    if (web) {
      const size = fs.statSync(web).size;
      return streamFile(web, "image/webp", size, null, "private, max-age=600");
    }
  }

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
  const size = fs.statSync(safe).size;
  const isVideo = VIDEO_EXTS.has(ext);
  const range = parseRange(req.headers.get("range"), size);
  const cache = wantThumb ? "private, max-age=300" : "private, max-age=120";

  if (isVideo || size > STREAM_AFTER) {
    return streamFile(safe, type, size, range, cache);
  }

  const data = fs.readFileSync(safe);
  return new NextResponse(data, {
    headers: {
      "Content-Type": type,
      "Content-Length": String(data.length),
      "Cache-Control": cache,
      "Accept-Ranges": "bytes",
    },
  });
}
