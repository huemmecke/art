#!/usr/bin/env node
/**
 * Startet Werkarchiv Studio lokal auf http://127.0.0.1:8787
 * Data: CATALOG_DATA_ROOT (Default ~/CatalogData/werkarchiv)
 * Wenn Port belegt: alten Prozess beenden (oder laufende Instanz wiederverwenden).
 */
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const studioRoot = path.resolve(__dirname, "..");
const port = Number(process.env.STUDIO_PORT || "8787");
const host = "127.0.0.1";
const url = `http://${host}:${port}`;

function expandHome(p) {
  if (p.startsWith("~/")) return path.join(os.homedir(), p.slice(2));
  return p;
}

const demo =
  process.env.STUDIO_DEMO === "1" || process.env.STUDIO_DEMO === "true";
const fixturesRoot = path.join(studioRoot, "fixtures");
const sampleCatalog = path.join(fixturesRoot, "sample-catalog.json");
const fixtureCatalog = path.join(fixturesRoot, "catalog.json");
if (demo) {
  fs.mkdirSync(fixturesRoot, { recursive: true });
  // Always refresh from sample so sync updates Vocab-Demo + Placeholder-Bild
  if (fs.existsSync(sampleCatalog)) {
    fs.copyFileSync(sampleCatalog, fixtureCatalog);
  }
}

const dataRoot = expandHome(
  demo
    ? fixturesRoot
    : process.env.CATALOG_DATA_ROOT || path.join(os.homedir(), "CatalogData", "werkarchiv")
);
process.env.CATALOG_DATA_ROOT = dataRoot;
if (demo) process.env.STUDIO_DEMO = "1";

const catalogPath = process.env.CATALOG_JSON
  ? expandHome(process.env.CATALOG_JSON)
  : path.join(dataRoot, "catalog.json");

function sleep(ms) {
  spawnSync(process.execPath, ["-e", `Atomics.wait(new Int32Array(new SharedArrayBuffer(4)),0,0,${ms})`], {
    stdio: "ignore",
  });
}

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

function listListenerPids() {
  const r = spawnSync("lsof", ["-nP", `-iTCP:${port}`, "-sTCP:LISTEN", "-t"], {
    encoding: "utf8",
  });
  return (r.stdout || "")
    .split(/\s+/)
    .map((s) => s.trim())
    .filter(Boolean)
    .filter((pid) => pid !== String(process.pid));
}

function portFree() {
  return new Promise((resolve) => {
    const srv = net.createServer();
    srv.once("error", () => resolve(false));
    srv.once("listening", () => {
      srv.close(() => resolve(true));
    });
    srv.listen(port, host);
  });
}

function freePort() {
  if (process.platform !== "darwin" && process.platform !== "linux") return;
  for (let attempt = 0; attempt < 5; attempt++) {
    const pids = listListenerPids();
    if (!pids.length) return;
    for (const pid of pids) {
      console.log(`==> Port ${port} belegt (PID ${pid}) — kill…`);
      try {
        process.kill(Number(pid), attempt < 2 ? "SIGTERM" : "SIGKILL");
      } catch {
        /* gone */
      }
      // Parent shell sometimes holds child node — also kill process group via kill -9
      spawnSync("kill", ["-9", pid], { stdio: "ignore" });
    }
    sleep(400);
  }
}

function catalogStats(filePath) {
  if (!fs.existsSync(filePath)) return { works: 0, assets: 0, exists: false };
  try {
    const raw = JSON.parse(fs.readFileSync(filePath, "utf8"));
    return {
      exists: true,
      works: Number(raw.work_count ?? raw.works?.length ?? 0),
      assets: Number(raw.asset_count ?? raw.assets?.length ?? 0),
    };
  } catch {
    return { works: 0, assets: 0, exists: true };
  }
}

function printBanner(stats) {
  const isFixtures = path.resolve(dataRoot) === path.resolve(fixturesRoot);
  console.log("");
  console.log("  Werkarchiv Studio (Next.js)");
  console.log(`  → ${url}/katalog`);
  if (demo || isFixtures) {
    console.log("  Mode:     ★ DEMO (studio/fixtures) — keine echten Motive ★");
  }
  console.log(`  Data root: ${dataRoot}`);
  console.log(
    `  catalog.json: ${catalogPath}${stats.exists ? "" : "  ★ FEHLT ★"}`
  );
  if (stats.exists) {
    console.log(`  Motive:    ${stats.works}   Assets: ${stats.assets}`);
  }
  const profileCandidates = [
    path.join(studioRoot, "..", "catalog", "config", "archives", "mh.yaml"),
    path.join(studioRoot, "config", "archive-profile.yaml"),
  ];
  const profilePath = profileCandidates.find((p) => fs.existsSync(p)) || null;
  console.log(
    `  Archiv-Profil: ${profilePath || "FEHLT — Dropdowns werden Freitext (sync catalog/config oder studio/config)"}`
  );
  if (!stats.exists && !demo && !isFixtures) {
    console.log("");
    console.log("  ★ catalog.json fehlt unter Data root.");
    console.log("    Prüfen: ls \"$CATALOG_DATA_ROOT/catalog.json\"");
    console.log("    Oder:   bash catalog/scripts/studio_doctor_mac.sh");
  }
  console.log("");
}

async function main() {
  const stats = catalogStats(catalogPath);
  printBanner(stats);

  const info = await fetchInfo();
  if (info) {
    const sameRoot =
      path.resolve(info.data_root || "") === path.resolve(dataRoot);
    const sameCatalog =
      path.resolve(info.catalog_path || "") === path.resolve(catalogPath);
    const same = sameRoot && sameCatalog;
    if (same) {
      console.log(`==> Studio läuft bereits mit diesem Data-Root → ${url}/katalog`);
      console.log(
        `    live: demo=${Boolean(info.demo)} works=${info.work_count ?? "?"} data_root=${info.data_root}`
      );
      console.log("    (Browser: http://127.0.0.1:8787 — nicht Cursor-Cloud-Preview)");
      process.exit(0);
    }
    console.log(
      `==> Alter Server (data_root=${info.data_root || "?"}) ≠ gewünscht — Port freigeben…`
    );
  }

  freePort();
  if (!(await portFree())) {
    freePort();
    sleep(600);
  }
  if (!(await portFree())) {
    console.error(
      `Port ${port} bleibt belegt. Manuell:\n  lsof -nP -iTCP:${port} -sTCP:LISTEN\n  kill -9 <PID>`
    );
    process.exit(1);
  }

  const nextBin = path.join(studioRoot, "node_modules", "next", "dist", "bin", "next");
  if (!fs.existsSync(nextBin)) {
    console.error("next fehlt — zuerst: npm install (im Ordner studio/)");
    process.exit(1);
  }
  const args = ["dev", "-p", String(port), "-H", host];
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
