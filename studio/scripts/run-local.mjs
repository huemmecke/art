#!/usr/bin/env node
/**
 * Startet Werkarchiv Studio lokal auf http://127.0.0.1:8787
 * Data: CATALOG_DATA_ROOT (Default ~/CatalogData/werkarchiv)
 */
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const studioRoot = path.resolve(__dirname, "..");
const port = process.env.STUDIO_PORT || "8787";
const host = "127.0.0.1";
const url = `http://${host}:${port}`;

function expandHome(p) {
  if (p.startsWith("~/")) return path.join(os.homedir(), p.slice(2));
  return p;
}

const dataRoot = expandHome(
  process.env.CATALOG_DATA_ROOT || path.join(os.homedir(), "CatalogData", "werkarchiv")
);
process.env.CATALOG_DATA_ROOT = dataRoot;

const catalogPath = process.env.CATALOG_JSON
  ? expandHome(process.env.CATALOG_JSON)
  : path.join(dataRoot, "catalog.json");

console.log("");
console.log("  Werkarchiv Studio (Next.js)");
console.log(`  → ${url}`);
console.log(`  Data root: ${dataRoot}`);
console.log(
  `  catalog.json: ${catalogPath}${fs.existsSync(catalogPath) ? "" : "  (fehlt noch — leere Liste ok)"}`
);
console.log("");

const nextBin = path.join(studioRoot, "node_modules", "next", "dist", "bin", "next");
const args = ["dev", "-p", port, "-H", host];
const child = spawn(process.execPath, [nextBin, ...args], {
  cwd: studioRoot,
  stdio: "inherit",
  env: process.env,
});

child.on("exit", (code) => process.exit(code ?? 0));
