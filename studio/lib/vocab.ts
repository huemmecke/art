/** Shared vocab helpers — safe for client + server (no fs). */

export type VocabTerm = {
  id: string;
  label?: string;
  label_de?: string;
  label_en?: string;
  slug?: string;
  aat?: string;
  aliases?: string[];
  has_volume?: boolean;
  default_object_type?: string;
  default_materials?: string[];
};

export type ArchiveProfile = {
  schema?: string;
  archive_id?: string;
  label?: string;
  language?: string;
  object_types?: VocabTerm[];
  materials?: VocabTerm[];
  techniques?: VocabTerm[];
  work_groups?: VocabTerm[];
  media_roles?: VocabTerm[];
};

export function termLabel(term: VocabTerm | undefined | null, lang = "de"): string {
  if (!term) return "";
  if (lang === "de") return term.label_de || term.label || term.label_en || term.id;
  return term.label_en || term.label || term.label_de || term.id;
}

export function findTerm(
  terms: VocabTerm[] | undefined,
  raw: string | null | undefined
): VocabTerm | null {
  if (!terms?.length || raw == null || !String(raw).trim()) return null;
  const needle = String(raw).trim().toLowerCase();
  for (const term of terms) {
    const candidates = [
      term.id,
      term.label,
      term.label_de,
      term.label_en,
      term.slug,
      ...(term.aliases || []),
    ];
    if (candidates.some((c) => c && String(c).trim().toLowerCase() === needle)) {
      return term;
    }
  }
  return null;
}

export function displayVocab(
  terms: VocabTerm[] | undefined,
  raw: string | null | undefined,
  lang = "de"
): string {
  if (raw == null || !String(raw).trim()) return "";
  const hit = findTerm(terms, raw);
  return hit ? termLabel(hit, lang) : String(raw);
}
