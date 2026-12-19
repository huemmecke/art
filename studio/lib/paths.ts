import fs from "node:fs";
import os from "node:os";
import path from "node:path";

export const STUDIO_ROOT = path.resolve(process.cwd());
export const REPO_ROOT = path.resolve(STUDIO_ROOT, "..");
export const PLAN_PATH = path.join(STUDIO_ROOT, "project", "plan.yaml");
export const REPORTS_DIR = path.join(REPO_ROOT, "catalog", "docs", "reports");
export const TICKETS_DIR = path.join(REPO_ROOT, "catalog", "board", "tickets");
export const FONTS_DIR = path.join(REPO_ROOT, "fonts");
export const PIPELINE_CONFIG = path.join(REPO_ROOT, "catalog", "config", "pipeline.yaml");

function expandUser(p: string): string {
  if (p.startsWith("~/")) return path.join(os.homedir(), p.slice(2));
  if (p === "~") return os.homedir();
  return p;
}

function ensureFixtureCatalog(): string {
  const fixtures = path.join(STUDIO_ROOT, "fixtures");
  const catalog = path.join(fixtures, "catalog.json");
  const sample = path.join(fixtures, "sample-catalog.json");
  // Seed or refresh demo catalog when sample is newer / missing target
  if (fs.existsSync(sample)) {
    const needCopy =
      !fs.existsSync(catalog) ||
      fs.statSync(sample).mtimeMs > fs.statSync(catalog).mtimeMs;
    if (needCopy) fs.copyFileSync(sample, catalog);
  }
  return fixtures;
}

/** True when the resolved root is the bundled demo fixtures. */
export function isDemoDataRoot(dataRoot: string): boolean {
  const fixtures = path.join(STUDIO_ROOT, "fixtures");
  return path.resolve(dataRoot) === path.resolve(fixtures);
}

export function resolveDataRoot(): string {
  // Explicit demo only — never silently swap real CatalogData for fixtures.
  if (process.env.STUDIO_DEMO === "1" || process.env.STUDIO_DEMO === "true") {
    return ensureFixtureCatalog();
  }

  const env = process.env.CATALOG_DATA_ROOT;
  if (env) return path.resolve(expandUser(env));

  // Match pipeline.yaml default when env unset.
  let configured = "~/CatalogData";
  try {
    const raw = fs.readFileSync(PIPELINE_CONFIG, "utf8");
    const m = raw.match(/^\s*data_root:\s*(.+)$/m);
    if (m) configured = m[1].replace(/#.*$/, "").trim().replace(/^["']|["']$/g, "");
  } catch {
    /* optional */
  }
  let root = path.resolve(expandUser(configured));
  // Prefer werkarchiv when it has the real catalog + ready media
  // (auch wenn unter ~/CatalogData/catalog.json ein Altfile liegt).
  const werk = path.join(root, "werkarchiv");
  const werkCatalog = path.join(werk, "catalog.json");
  const werkReady = path.join(werk, "work", "ready");
  if (fs.existsSync(werkCatalog) && fs.existsSync(werkReady)) {
    root = werk;
  } else if (
    fs.existsSync(werkCatalog) &&
    !fs.existsSync(path.join(root, "catalog.json"))
  ) {
    root = werk;
  } else if (
    fs.existsSync(werk) &&
    !fs.existsSync(path.join(root, "catalog.json"))
  ) {
    root = werk;
  }

  // No silent fixtures fallback. Empty/missing catalog → empty UI with warning,
  // not a fake "Demo Motiv" that looks like a broken sync.
  return root;
}

export function resolveCatalogPath(dataRoot?: string): string {
  if (process.env.CATALOG_JSON) {
    return path.resolve(expandUser(process.env.CATALOG_JSON));
  }
  return path.join(dataRoot || resolveDataRoot(), "catalog.json");
}

export function assertInside(root: string, candidate: string): string | null {
  const resolved = path.resolve(candidate);
  const rootResolved = path.resolve(root);
  if (resolved !== rootResolved && !resolved.startsWith(rootResolved + path.sep)) {
    return null;
  }
  return resolved;
}
