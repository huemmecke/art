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

/** Variante innerhalb eines Werks (__v2, __video1, __framed…). */
export function isVariantAssetId(assetId: string | null | undefined): boolean {
  if (!assetId) return false;
  return /__(v\d+|video\d*|framed\d*|frontal)/i.test(assetId);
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
 * Work-Level Preview für Katalog-Grid (ein Bild pro Werk).
 * Nicht für einzelne Gruppen-Mitglieder verwenden.
 */
export function resolvePreviewThumb(root: string, rel: string): string | null {
  const id = workIdGuessFromPath(rel);
  if (!id) return null;
  const variants = [id, id.toUpperCase(), id.toLowerCase()];
  const candidates: string[] = [];
  for (const v of variants) {
    for (const ext of [".webp", ".jpg", ".jpeg"]) {
      candidates.push(path.join(root, "derivatives", "preview", `${v}${ext}`));
    }
  }
  return firstExisting(root, candidates);
}

/**
 * Per-Asset Thumb/Poster — exakte asset_id, kein Work-Preview-Fallback.
 * Sonst sehen __v3 / __video1 alle gleich aus.
 */
export function resolveAssetThumb(
  root: string,
  assetId: string | null | undefined,
  rel?: string | null
): string | null {
  const ids: string[] = [];
  if (assetId) ids.push(assetId);
  if (rel) {
    const stem = path.basename(rel).replace(/\.[^.]+$/, "");
    if (stem && !ids.includes(stem)) ids.push(stem);
  }
  if (!ids.length) return null;

  const candidates: string[] = [];
  for (const id of ids) {
    for (const v of [id, id.toUpperCase(), id.toLowerCase()]) {
      for (const dir of ["thumb", "web", "poster"]) {
        for (const ext of [".webp", ".jpg", ".jpeg"]) {
          candidates.push(path.join(root, "derivatives", dir, `${v}${ext}`));
        }
      }
    }
  }
  return firstExisting(root, candidates);
}

/** Werkfoto-WebP unter derivatives/web/{stem}.webp — keine Video-Stills. */
export function resolveWebStill(root: string, rel: string | null | undefined): string | null {
  if (!rel || isVideoPath(rel)) return null;
  const stem = path.basename(rel).replace(/\.[^.]+$/, "");
  if (!stem || /__kf\d+$/i.test(stem)) return null;
  const candidates: string[] = [];
  for (const v of [stem, stem.toUpperCase(), stem.toLowerCase()]) {
    candidates.push(path.join(root, "derivatives", "web", `${v}.webp`));
  }
  return firstExisting(root, candidates);
}
