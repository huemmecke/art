#!/usr/bin/env node
/**
 * Startet Werkarchiv Studio lokal auf http://127.0.0.1:8787
 * Data: CATALOG_DATA_ROOT (Default ~/CatalogData/werkarchiv)
 * Wenn Port belegt: alten Prozess beenden (oder laufende Instanz wiederverwenden).
 */
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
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

function fetchInfo() {
  return new Promise((resolve) => {
    const req = http.get(`${url}/api/info`, { timeout: 800 }, (res) => {
      let body = "";
      res.on("data", (c) => (body += c));
      res.on("end", () => {
        try {
          resolve(JSON.parse(body));
        } catch {
          resolve(null);
        }
      });
    });
    req.on("error", () => resolve(null));
    req.on("timeout", () => {
      req.destroy();
      resolve(null);
    });
  });
}

function freePort() {
  if (process.platform === "darwin" || process.platform === "linux") {
    const r = spawnSync("lsof", ["-nP", `-iTCP:${port}`, "-sTCP:LISTEN", "-t"], {
      encoding: "utf8",
    });
    const pids = (r.stdout || "")
      .split(/\s+/)
      .map((s) => s.trim())
      .filter(Boolean);
    for (const pid of pids) {
      if (pid === String(process.pid)) continue;
      console.log(`==> Port ${port} belegt (PID ${pid}) — beende alten Prozess…`);
      try {
        process.kill(Number(pid), "SIGTERM");
      } catch {
        /* already gone */
      }
    }
    // kurz warten
    spawnSync("sleep", ["0.4"]);
  }
}

async function main() {
  console.log("");
  console.log("  Werkarchiv Studio (Next.js)");
  console.log(`  → ${url}/katalog`);
  console.log(`  Data root: ${dataRoot}`);
  console.log(
    `  catalog.json: ${catalogPath}${fs.existsSync(catalogPath) ? "" : "  (fehlt noch — Demo/leer ok)"}`
  );
  console.log("");

  const info = await fetchInfo();
  if (info) {
    const same =
      path.resolve(info.data_root || "") === path.resolve(dataRoot) ||
      path.resolve(info.catalog_path || "") === path.resolve(catalogPath);
    if (same) {
      console.log(`==> Studio läuft bereits mit diesem Data-Root → ${url}/katalog`);
      process.exit(0);
    }
    freePort();
  } else {
    // Port kann belegt sein ohne gültiges /api/info
    freePort();
  }

  const nextBin = path.join(studioRoot, "node_modules", "next", "dist", "bin", "next");
  if (!fs.existsSync(nextBin)) {
    console.error("next fehlt — zuerst: npm install (im Ordner studio/)");
    process.exit(1);
  }
  const args = ["dev", "-p", port, "-H", host];
  const child = spawn(process.execPath, [nextBin, ...args], {
    cwd: studioRoot,
    stdio: "inherit",
    env: process.env,
  });
  child.on("exit", (code) => process.exit(code ?? 0));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
