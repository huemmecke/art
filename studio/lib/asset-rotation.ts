import fs from "node:fs";
import path from "node:path";
import { resolveDataRoot } from "@/lib/paths";

type RotationFile = {
  updated_at?: string;
  rotations: Record<string, number>;
};

function rotationPath(root: string): string {
  return path.join(root, "studio", "asset-rotations.json");
}

export function normalizeRotation(value: number): number {
  const n = ((Math.round(value / 90) * 90) % 360 + 360) % 360;
  return n;
}

export function loadRotations(root = resolveDataRoot()): Record<string, number> {
  const p = rotationPath(root);
  if (!fs.existsSync(p)) return {};
  try {
    const raw = JSON.parse(fs.readFileSync(p, "utf8")) as RotationFile;
    const out: Record<string, number> = {};
    for (const [key, value] of Object.entries(raw.rotations || {})) {
      const deg = normalizeRotation(Number(value) || 0);
      if (deg) out[key] = deg;
    }
    return out;
  } catch {
    return {};
  }
}

export function rotateAsset(key: string, delta = 90): number {
  const root = resolveDataRoot();
  const rotations = loadRotations(root);
  const next = normalizeRotation((rotations[key] || 0) + delta);
  if (next) rotations[key] = next;
  else delete rotations[key];
  const p = rotationPath(root);
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(
    p,
    `${JSON.stringify({ updated_at: new Date().toISOString(), rotations }, null, 2)}\n`,
    "utf8"
  );
  return next;
}
