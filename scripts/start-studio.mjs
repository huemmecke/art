#!/usr/bin/env node
/**
 * Startet Werkarchiv Studio aus dem Projektroot (…/werkarchiv).
 * - holt studio/ + fonts/ bei Bedarf vom GitHub-PR-Branch
 * - npm install in studio/
 * - nutzt ~/CatalogData/werkarchiv oder Demo-Fixtures
 *
 *   npm run studio
 *   node scripts/start-studio.mjs --ensure-only
 */
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, "..");
const studioRoot = path.join(root, "studio");
const ensureOnly = process.argv.includes("--ensure-only");
const branch = process.env.CATALOG_BRANCH || "cursor/studio-group-ui-de5c";
const repoUrl = process.env.CATALOG_REPO_URL || "https://github.com/huemmecke/art.git";

function expandHome(p) {
  if (p.startsWith("~/")) return path.join(os.homedir(), p.slice(2));
  if (p === "~") return os.homedir();
  return p;
}

function log(msg) {
  console.log(`==> ${msg}`);
}

function run(cmd, args, opts = {}) {
  const r = spawnSync(cmd, args, {
    cwd: opts.cwd || root,
    stdio: "inherit",
    env: { ...process.env, ...(opts.env || {}) },
    shell: false,
  });
  if (r.status !== 0) {
    throw new Error(`${cmd} ${args.join(" ")} failed (${r.status})`);
  }
}

function copyTree(src, dest) {
  fs.mkdirSync(dest, { recursive: true });
  for (const name of fs.readdirSync(src)) {
    if (name === "node_modules" || name === ".next" || name === ".DS_Store") continue;
    const from = path.join(src, name);
    const to = path.join(dest, name);
    const st = fs.statSync(from);
    if (st.isDirectory()) copyTree(from, to);
    else fs.copyFileSync(from, to);
  }
}

function ensureStudio() {
  const pkg = path.join(studioRoot, "package.json");
  if (fs.existsSync(pkg)) {
    const raw = fs.readFileSync(pkg, "utf8");
    if (raw.includes('"studio"') || raw.includes("werkarchiv-studio")) {
      return;
    }
  }

  log(`studio/ fehlt — hole Branch ${branch}…`);
  const gitCheck = spawnSync("git", ["--version"], { stdio: "ignore" });
  if (gitCheck.error || gitCheck.status !== 0) {
    throw new Error("git fehlt — bitte git installieren");
  }
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "werkarchiv-studio-"));
  try {
    run("git", ["clone", "--branch", branch, "--single-branch", "--depth", "1", repoUrl, path.join(tmp, "art")]);
    const srcStudio = path.join(tmp, "art", "studio");
    const srcFonts = path.join(tmp, "art", "fonts");
    if (!fs.existsSync(path.join(srcStudio, "package.json"))) {
      throw new Error("studio/package.json fehlt im Clone");
    }
    copyTree(srcStudio, studioRoot);
    if (fs.existsSync(srcFonts)) copyTree(srcFonts, path.join(root, "fonts"));
    const cmd = path.join(studioRoot, "Katalog-studio.command");
    if (fs.existsSync(cmd)) fs.chmodSync(cmd, 0o755);
    log("studio/ + fonts/ bereit");
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
}

function ensureDemoCatalog() {
  const fixtures = path.join(studioRoot, "fixtures");
  const demoCatalog = path.join(fixtures, "catalog.json");
  const sample = path.join(fixtures, "sample-catalog.json");
  if (!fs.existsSync(demoCatalog) && fs.existsSync(sample)) {
    fs.copyFileSync(sample, demoCatalog);
  }
  return fixtures;
}

function resolveDataRoot() {
  const demo =
    process.env.STUDIO_DEMO === "1" || process.env.STUDIO_DEMO === "true";
  if (demo) return ensureDemoCatalog();

  if (process.env.CATALOG_DATA_ROOT) {
    return expandHome(process.env.CATALOG_DATA_ROOT);
  }
  const mac = path.join(os.homedir(), "CatalogData", "werkarchiv");
  if (fs.existsSync(path.join(mac, "catalog.json"))) return mac;
  if (fs.existsSync(mac)) return mac;

  // No silent fixtures: empty CatalogData path so UI shows missing catalog,
  // unless the operator explicitly asked for DEMO.
  log(
    "WARN: ~/CatalogData/werkarchiv fehlt — starte mit diesem Pfad (leer). " +
      "Für Demo: STUDIO_DEMO=1 npm run studio"
  );
  return mac;
}

function ensureDeps() {
  const nextBin = path.join(studioRoot, "node_modules", "next", "dist", "bin", "next");
  if (fs.existsSync(nextBin)) return;
  log("npm install in studio/…");
  run("npm", ["install"], { cwd: studioRoot });
}

function startDev(dataRoot) {
  process.env.CATALOG_DATA_ROOT = dataRoot;
  const port = process.env.STUDIO_PORT || "8787";
  const host = "127.0.0.1";
  const url = `http://${host}:${port}`;
  const catalogPath = process.env.CATALOG_JSON
    ? expandHome(process.env.CATALOG_JSON)
    : path.join(dataRoot, "catalog.json");

  console.log("");
  console.log("  Werkarchiv Studio");
  console.log(`  → ${url}/katalog`);
  console.log(`  Data: ${dataRoot}`);
  console.log(
    `  catalog.json: ${catalogPath}${fs.existsSync(catalogPath) ? "" : "  (Demo/leer ok)"}`
  );
  console.log("");

  const runLocal = path.join(studioRoot, "scripts", "run-local.mjs");
  const child = spawn(process.execPath, [runLocal], {
    cwd: studioRoot,
    stdio: "inherit",
    env: process.env,
  });
  child.on("exit", (code) => process.exit(code ?? 0));
}

try {
  ensureStudio();
  ensureDemoCatalog();
  if (ensureOnly) {
    // soft: don't fail root npm install if studio deps heavy — only scaffold
    process.exit(0);
  }
  ensureDeps();
  startDev(resolveDataRoot());
} catch (err) {
  console.error(err instanceof Error ? err.message : err);
  process.exit(1);
}
