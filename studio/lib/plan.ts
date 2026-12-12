import fs from "node:fs";
import path from "node:path";
import yaml from "js-yaml";
import { PLAN_PATH, REPORTS_DIR, REPO_ROOT, TICKETS_DIR } from "@/lib/paths";
import type { Plan } from "@/lib/types";

export function loadPlan(): Plan {
  if (!fs.existsSync(PLAN_PATH)) return { phases: [], todos: [], constants: {} };
  const raw = fs.readFileSync(PLAN_PATH, "utf8");
  return (yaml.load(raw) as Plan) || { phases: [], todos: [], constants: {} };
}

export function listReports() {
  if (!fs.existsSync(REPORTS_DIR)) return [];
  return fs
    .readdirSync(REPORTS_DIR)
    .filter((n) => n.endsWith(".md"))
    .sort()
    .reverse()
    .map((name) => ({
      name,
      path: path.relative(REPO_ROOT, path.join(REPORTS_DIR, name)),
    }));
}

export function listTickets() {
  if (!fs.existsSync(TICKETS_DIR)) return [];
  return fs
    .readdirSync(TICKETS_DIR)
    .filter((n) => /^T\d+/i.test(n) && n.endsWith(".md"))
    .sort()
    .map((name) => {
      const full = path.join(TICKETS_DIR, name);
      const text = fs.readFileSync(full, "utf8");
      const title =
        text.match(/^title:\s*(.+)$/m)?.[1]?.trim().replace(/^["']|["']$/g, "") ||
        text.match(/^#\s+(.+)$/m)?.[1]?.trim() ||
        name.replace(/\.md$/, "");
      const status =
        text.match(/^status:\s*(.+)$/m)?.[1]?.trim().replace(/^["']|["']$/g, "") || "";
      return {
        id: name.replace(/\.md$/, ""),
        title,
        status,
        path: path.relative(REPO_ROOT, full),
      };
    });
}
