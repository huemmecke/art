import fs from "node:fs";
import path from "node:path";
import yaml from "js-yaml";
import { PIPELINE_CONFIG, REPO_ROOT } from "@/lib/paths";
import type { ArchiveProfile } from "@/lib/vocab";

export type { ArchiveProfile, VocabTerm } from "@/lib/vocab";
export { displayVocab, findTerm, termLabel } from "@/lib/vocab";

function resolveArchiveProfilePath(): string | null {
  if (!fs.existsSync(PIPELINE_CONFIG)) return null;
  const raw = fs.readFileSync(PIPELINE_CONFIG, "utf8");
  const m = raw.match(/^\s*archive_profile:\s*(.+)$/m);
  if (!m) {
    const fallback = path.join(REPO_ROOT, "catalog", "config", "archives", "mh.yaml");
    return fs.existsSync(fallback) ? fallback : null;
  }
  const rel = m[1].replace(/#.*$/, "").trim().replace(/^["']|["']$/g, "");
  if (!rel) return null;
  if (path.isAbsolute(rel)) return rel;
  return path.join(REPO_ROOT, "catalog", "config", rel);
}

export function loadArchiveProfile(): ArchiveProfile | null {
  const file = resolveArchiveProfilePath();
  if (!file || !fs.existsSync(file)) return null;
  const data = yaml.load(fs.readFileSync(file, "utf8")) as ArchiveProfile | null;
  return data || null;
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
