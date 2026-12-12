import fs from "node:fs";
import path from "node:path";
import { resolveCatalogPath, resolveDataRoot } from "@/lib/paths";
import type { CatalogFile, Work, WorkPatch } from "@/lib/types";

export function loadCatalog(): { catalog: CatalogFile; path: string; dataRoot: string } {
  const dataRoot = resolveDataRoot();
  const catalogPath = resolveCatalogPath(dataRoot);
  if (!fs.existsSync(catalogPath)) {
    return {
      dataRoot,
      path: catalogPath,
      catalog: {
        schema: "huemmecke.catalog/v0",
        work_count: 0,
        asset_count: 0,
        works: [],
      },
    };
  }
  const catalog = JSON.parse(fs.readFileSync(catalogPath, "utf8")) as CatalogFile;
  return { catalog, path: catalogPath, dataRoot };
}

export function saveCatalog(catalog: CatalogFile, catalogPath: string): void {
  fs.mkdirSync(path.dirname(catalogPath), { recursive: true });
  fs.writeFileSync(catalogPath, `${JSON.stringify(catalog, null, 2)}\n`, "utf8");
}

export function updateWork(payload: WorkPatch): Work {
  const { catalog, path: catalogPath } = loadCatalog();
  const works = catalog.works || [];
  const work = works.find((w) => w.work_id === payload.work_id);
  if (!work) throw new Error(`unknown work ${payload.work_id}`);

  const cat = (work.catalog ||= {});
  if (payload.title !== undefined) cat.title = payload.title;
  if (payload.description !== undefined) cat.description = payload.description;
  if (payload.keywords !== undefined) cat.keywords = payload.keywords;
  if (payload.work_group !== undefined) cat.work_group = payload.work_group;
  if (payload.object_type !== undefined) cat.object_type = payload.object_type;
  if (payload.materials !== undefined) cat.materials = payload.materials;
  if (payload.also_on !== undefined) work.also_on = payload.also_on;
  if (payload.notes !== undefined) {
    work.enrichment = { ...(work.enrichment || {}), notes: payload.notes };
  }

  if (payload.year !== undefined && payload.year !== "") {
    const cy = (work.creation_year ||= {});
    const asNum = Number(payload.year);
    cy.value = Number.isFinite(asNum) ? asNum : payload.year;
    cy.source = "manual";
    cy.needs_review = false;
  }

  if (payload.technique !== undefined) {
    work.technique = {
      ...(work.technique || {}),
      value: payload.technique || null,
      source: "manual",
      needs_review: false,
    };
    cat.technique = payload.technique || "";
  }

  const capIn = payload.capture;
  if (capIn) {
    const cap = (work.capture ||= {});
    if (capIn.datetime) {
      cap.datetime = capIn.datetime;
      cap.source = "manual";
    }
    if (capIn.location) {
      cap.location = { ...(cap.location || {}), ...capIn.location, source: "manual" };
    }
    if (capIn.device_text) {
      const parts = capIn.device_text.split(/\s+/);
      const device = { ...(cap.device || {}) };
      if (parts.length === 1) device.model = parts[0];
      else {
        device.make = parts[0];
        device.model = parts.slice(1).join(" ");
      }
      cap.device = device;
    }
  }

  const frontal = payload.set_frontal || payload.frontal_asset_id;
  if (frontal) {
    const aid = frontal;
    const members = work.members || {};
    for (const role of ["stills", "framed", "videos"] as const) {
      for (const m of members[role] || []) {
        if (m.role === "frontal" && m.asset_id !== aid) {
          if (!String(m.asset_id || "").endsWith("__frontal")) {
            m.role = role === "stills" ? "still" : m.role;
          }
        }
        if (m.asset_id === aid) m.role = "frontal";
      }
    }
    work.presentation = {
      ...(work.presentation || {}),
      frontal_asset_id: aid,
      status: "ok",
      confidence: 1,
      source: "manual",
      needs_review: false,
      notes: "manuell in Studio",
    };
  }

  catalog.work_count = (catalog.works || []).length;
  saveCatalog(catalog, catalogPath);
  return work;
}

export function allMembers(work: Work) {
  const m = work.members || {};
  return [...(m.stills || []), ...(m.framed || []), ...(m.videos || [])];
}

export function isVideoMember(member: { role?: string; path?: string }) {
  return member.role === "video" || /\.(mov|mp4|m4v)$/i.test(member.path || "");
}

export function workYear(work: Work) {
  const v = work.creation_year?.value;
  return v == null ? "" : String(v);
}

export function workTechnique(work: Work) {
  return work.technique?.value || work.catalog?.technique || "";
}

export function workTitle(work: Work) {
  return work.catalog?.title || "";
}
