import fs from "node:fs";
import path from "node:path";
import { assertInside } from "@/lib/paths";

const VIDEO_RE = /\.(mov|mp4|m4v)$/i;

/** Work-ID-ähnlicher Stem aus Dateiname (MH-2024-ABCDEF…). */
export function workIdGuessFromPath(rel: string): string | null {
  const base = path.basename(rel || "").replace(/\.[^.]+$/, "");
  if (!base) return null;
  const m = base.match(/^(MH-(?:TEMP-)?[A-Za-z0-9]+-[A-Za-z0-9]+)/i);
  return m ? m[1] : base;
}

export function isVideoPath(rel: string): boolean {
  return VIDEO_RE.test(rel || "");
}

function firstExisting(root: string, candidates: string[]): string | null {
  for (const abs of candidates) {
    const safe = assertInside(root, abs);
    if (!safe) continue;
    try {
      if (fs.existsSync(safe) && fs.statSync(safe).isFile()) return safe;
    } catch {
      /* ignore */
    }
  }
  return null;
}

/**
 * Studio-Grid-Preview: bevorzugt WebP unter derivatives/preview/{work_id}.webp
 * (Fallback: .jpg von Vision, dann thumb/poster).
 */
export function resolvePreviewThumb(root: string, rel: string): string | null {
  const id = workIdGuessFromPath(rel);
  if (!id) return null;
  const variants = [id, id.toUpperCase(), id.toLowerCase()];
  const previewDirs = ["preview", "thumb", "poster"];
  const exts = [".webp", ".jpg", ".jpeg"];
  const candidates: string[] = [];
  for (const dir of previewDirs) {
    for (const v of variants) {
      for (const ext of exts) {
        candidates.push(path.join(root, "derivatives", dir, `${v}${ext}`));
      }
    }
  }
  return firstExisting(root, candidates);
}

/** Asset-Thumb / Video-Poster nach asset_id. */
export function resolveAssetThumb(root: string, assetId: string | null | undefined): string | null {
  if (!assetId) return null;
  const variants = [assetId, assetId.toUpperCase(), assetId.toLowerCase()];
  const candidates: string[] = [];
  for (const dir of ["thumb", "poster", "preview"]) {
    for (const v of variants) {
      for (const ext of [".webp", ".jpg", ".jpeg"]) {
        candidates.push(path.join(root, "derivatives", dir, `${v}${ext}`));
      }
    }
  }
  return firstExisting(root, candidates);
}
