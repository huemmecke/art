import fs from "node:fs";
import path from "node:path";
import yaml from "js-yaml";
import { PIPELINE_CONFIG, REPO_ROOT, STUDIO_ROOT } from "@/lib/paths";
import type { ArchiveProfile } from "@/lib/vocab";

export type { ArchiveProfile, VocabTerm } from "@/lib/vocab";
export { displayVocab, findTerm, termLabel } from "@/lib/vocab";

/** Bundled fallback — always ships with studio/ (Mac sync without catalog/config). */
export const BUNDLED_ARCHIVE_PROFILE = path.join(
  STUDIO_ROOT,
  "config",
  "archive-profile.yaml"
);

function candidatesFromPipeline(): string[] {
  const out: string[] = [];
  if (!fs.existsSync(PIPELINE_CONFIG)) return out;
  try {
    const raw = fs.readFileSync(PIPELINE_CONFIG, "utf8");
    const m = raw.match(/^\s*archive_profile:\s*(.+)$/m);
    if (!m) return out;
    const rel = m[1].replace(/#.*$/, "").trim().replace(/^["']|["']$/g, "");
    if (!rel) return out;
    if (path.isAbsolute(rel)) {
      out.push(rel);
    } else {
      out.push(path.join(REPO_ROOT, "catalog", "config", rel));
      out.push(path.join(path.dirname(PIPELINE_CONFIG), rel));
    }
  } catch {
    /* optional */
  }
  return out;
}

/** Ordered paths to try until one exists and parses. */
export function archiveProfileCandidates(): string[] {
  const env = process.env.ARCHIVE_PROFILE || process.env.CATALOG_ARCHIVE_PROFILE;
  const list = [
    env ? path.resolve(env) : "",
    ...candidatesFromPipeline(),
    path.join(REPO_ROOT, "catalog", "config", "archives", "mh.yaml"),
    BUNDLED_ARCHIVE_PROFILE,
  ].filter(Boolean);
  // de-dupe, keep order
  return [...new Set(list)];
}

export function resolveArchiveProfilePath(): string | null {
  for (const file of archiveProfileCandidates()) {
    if (fs.existsSync(file)) return file;
  }
  return null;
}

export function loadArchiveProfile(): ArchiveProfile | null {
  for (const file of archiveProfileCandidates()) {
    if (!fs.existsSync(file)) continue;
    try {
      const data = yaml.load(fs.readFileSync(file, "utf8")) as ArchiveProfile | null;
      if (data && (data.object_types?.length || data.techniques?.length || data.work_groups?.length)) {
        return data;
      }
    } catch (err) {
      console.error(`[archive-profile] parse failed: ${file}`, err);
    }
  }
  return null;
}

/** Public subset for the Studio editor (no policy noise). */
export function archiveProfileForUi(profile: ArchiveProfile | null): ArchiveProfile | null {
  if (!profile) return null;
  return {
    schema: profile.schema,
    archive_id: profile.archive_id,
    label: profile.label,
    language: profile.language,
    object_types: profile.object_types || [],
    materials: profile.materials || [],
    techniques: profile.techniques || [],
    work_groups: profile.work_groups || [],
  };
}
