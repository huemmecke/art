import fs from "node:fs";
import path from "node:path";
import { assertInside } from "@/lib/paths";

const TEMP_AUTO_FILE = /^MH-TEMP-mh-(\d{4}|xxxx)-([a-z0-9]{6,12})(.*)$/i;

function underRoot(root: string, abs: string): boolean {
  const r = path.resolve(root);
  const a = path.resolve(abs);
  return a === r || a.startsWith(r + path.sep);
}

function existsFile(p: string): boolean {
  try {
    return fs.existsSync(p) && fs.statSync(p).isFile();
  } catch {
    return false;
  }
}

/** Kandidaten für ready/-Dateiname aus Katalog-Pfad / TEMP-Slug. */
export function readyNameCandidates(fileName: string): string[] {
  const names = new Set<string>();
  names.add(fileName);
  const stem = fileName.replace(/\.[^.]+$/, "");
  const ext = path.extname(fileName);

  const temp = TEMP_AUTO_FILE.exec(stem);
  if (temp) {
    const recovered = `MH-${temp[1].toUpperCase()}-${temp[2].toUpperCase()}${temp[3] || ""}`;
    names.add(recovered + ext);
    names.add(recovered.toLowerCase() + ext);
  }

  // MH-TEMP-foo → try without MH-TEMP-
  if (/^MH-TEMP-/i.test(stem)) {
    const rest = stem.replace(/^MH-TEMP-/i, "");
    names.add(rest + ext);
    names.add(rest.toUpperCase() + ext);
  }

  return [...names];
}

/**
 * Findet Mediendatei unter data_root trotz Rename/TEMP/flach vs. nested.
 */
export function resolveMediaFile(root: string, rel: string): string | null {
  if (!rel || rel.includes("..")) return null;

  const cleaned = rel.replace(/^\/+/, "").replace(/\\/g, "/");
  const base = path.basename(cleaned);
  const readyDir = path.join(root, "work", "ready");
  const candidates: string[] = [];

  if (path.isAbsolute(rel) && underRoot(root, rel)) {
    candidates.push(rel);
  }
  candidates.push(path.join(root, cleaned));

  for (const name of readyNameCandidates(base)) {
    candidates.push(path.join(readyDir, name));
  }

  // nested: work/ready/{id}/{file}
  const parts = cleaned.split("/");
  if (parts.includes("ready") && parts.length >= 3) {
    const leaf = parts[parts.length - 1];
    candidates.push(path.join(readyDir, leaf));
    for (const name of readyNameCandidates(leaf)) {
      candidates.push(path.join(readyDir, name));
    }
  }

  // Parent CatalogData → werkarchiv
  const werk = path.join(root, "werkarchiv");
  if (fs.existsSync(werk)) {
    candidates.push(path.join(werk, cleaned));
    for (const name of readyNameCandidates(base)) {
      candidates.push(path.join(werk, "work", "ready", name));
    }
  }

  const seen = new Set<string>();
  for (const c of candidates) {
    const abs = path.resolve(c);
    if (seen.has(abs)) continue;
    seen.add(abs);
    if (!underRoot(root, abs) && !underRoot(werk, abs)) continue;
    if (!assertInside(root, abs) && !assertInside(werk, abs)) {
      // assertInside null wenn außerhalb — unterRoot reicht als Gate
      if (!underRoot(root, abs) && !underRoot(werk, abs)) continue;
    }
    if (existsFile(abs)) return abs;
  }

  // Letzter Versuch: Stem ohne Extension, erste passende Datei in ready/
  if (fs.existsSync(readyDir)) {
    const stems = new Set(
      readyNameCandidates(base).map((n) => n.replace(/\.[^.]+$/, "").toLowerCase())
    );
    try {
      for (const ent of fs.readdirSync(readyDir)) {
        if (ent.startsWith(".")) continue;
        const stem = ent.replace(/\.[^.]+$/, "").toLowerCase();
        if (stems.has(stem)) {
          const hit = path.join(readyDir, ent);
          if (existsFile(hit)) return hit;
        }
      }
    } catch {
      /* ignore */
    }
  }

  return null;
}
