/* global window, document, fetch, console */

const state = {
  view: "catalog",
  works: [],
  plan: null,
  filter: "",
  selectedId: null,
  selectedAsset: null,
};

function $(sel, root = document) {
  return root.querySelector(sel);
}

function $$(sel, root = document) {
  return [...root.querySelectorAll(sel)];
}

function flash(msg) {
  const el = $("#flash");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(flash._t);
  flash._t = setTimeout(() => el.classList.remove("show"), 2200);
}

function statusClass(s) {
  return `status-pill status-${String(s || "todo").replace(/\s+/g, "_")}`;
}

function escapeHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

async function api(path, opts) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(opts?.headers || {}) },
    ...opts,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  if (res.status === 204) return null;
  return res.json();
}

function allMembers(work) {
  const m = work.members || {};
  return [...(m.stills || []), ...(m.framed || []), ...(m.videos || [])];
}

function mediaUrl(path) {
  return `/media?path=${encodeURIComponent(path || "")}`;
}

function isVideoMember(member) {
  return member.role === "video" || /\.(mov|mp4|m4v)$/i.test(member.path || "");
}

function setView(name) {
  state.view = name;
  if (name !== "detail") {
    state.selectedId = null;
    state.selectedAsset = null;
  }
  $$(".nav button").forEach((b) => b.classList.toggle("active", b.dataset.view === name));
  $$(".panel").forEach((p) => p.classList.remove("active"));
  if (name === "detail") {
    $("#panel-detail").classList.add("active");
    $$(".nav button").forEach((b) => b.classList.toggle("active", b.dataset.view === "catalog"));
  } else {
    $(`#panel-${name}`).classList.add("active");
  }
}

function motifThumb(work) {
  const members = allMembers(work);
  const frontalId = work.presentation && work.presentation.frontal_asset_id;
  const frontal = members.find((m) => m.asset_id === frontalId) || members.find((m) => m.role === "frontal");
  const still = members.find((m) => !isVideoMember(m));
  const pick = frontal || still || members[0];
  if (!pick || !pick.path) return `<div class="placeholder">kein Medium</div>`;
  const url = mediaUrl(pick.path);
  if (isVideoMember(pick)) {
    return `<video muted preload="metadata" src="${url}#t=0.1"></video>`;
  }
  return `<img loading="lazy" alt="" src="${url}" />`;
}

function workTitle(work) {
  return (work.catalog && work.catalog.title) || "";
}

function workYear(work) {
  const cy = work.creation_year || {};
  return cy.value != null ? cy.value : "";
}

function workTechnique(work) {
  const t = work.technique || {};
  if (t.value) return t.value;
  return (work.catalog && work.catalog.technique) || "";
}

function renderCatalog() {
  const q = state.filter.trim().toLowerCase();
  const list = state.works.filter((w) => {
    if (!q) return true;
    const cat = w.catalog || {};
    const hay = [w.work_id, cat.title, cat.description, workTechnique(w), workYear(w), ...(cat.keywords || [])]
      .join(" ")
      .toLowerCase();
    return hay.includes(q);
  });
  $("#catalog-count").textContent = `${list.length} Motive`;
  const grid = $("#motif-grid");
  if (!list.length) {
    grid.innerHTML = `<p class="empty">Keine Motive. catalog.json unter Data-Root prüfen oder Pipeline laufen lassen.</p>`;
    return;
  }
  grid.innerHTML = list
    .map((w) => {
      const n = allMembers(w).length;
      return `
    <button type="button" class="motif" data-id="${escapeHtml(w.work_id)}">
      <div class="motif-thumb">${motifThumb(w)}</div>
      <div class="motif-body">
        <p class="motif-id">${escapeHtml(w.work_id)}</p>
        <p class="motif-title">${escapeHtml(workTitle(w) || "ohne Titel")}</p>
        <p class="motif-meta">${n} Medien · ${escapeHtml(String(workYear(w) || "—"))} · ${escapeHtml(workTechnique(w) || "—")}</p>
      </div>
    </button>`;
    })
    .join("");
  $$(".motif", grid).forEach((btn) => {
    btn.addEventListener("click", () => openDetail(btn.dataset.id));
  });
}

function openDetail(id) {
  state.selectedId = id;
  const work = state.works.find((w) => w.work_id === id);
  if (!work) return;
  const members = allMembers(work);
  const frontalId = work.presentation && work.presentation.frontal_asset_id;
  state.selectedAsset = members.find((m) => m.asset_id === frontalId) || members[0] || null;
  setView("detail");
  renderDetail(work);
}

function closeDetail() {
  setView("catalog");
  renderCatalog();
}

function memberExif(work, member) {
  if (!member) return {};
  const capture = work.capture || {};
  const device = capture.device || {};
  return {
    asset_id: member.asset_id,
    path: member.path,
    role: member.role,
    variant_index: member.variant_index,
    legacy_name: member.legacy_name,
    capture_datetime: capture.datetime,
    capture_source: capture.source,
    location: capture.location,
    device,
    presentation: work.presentation || {},
    creation_year: work.creation_year || {},
    technique: work.technique || {},
  };
}

function gpsString(loc) {
  if (!loc) return "";
  if (typeof loc === "string") return loc;
  if (loc.lat == null || loc.lon == null) return "";
  return `${loc.lat}, ${loc.lon}`;
}

function renderDetail(work) {
  const cat = work.catalog || {};
  const pres = work.presentation || {};
  $("#detail-heading").textContent = `${work.work_id} — ${cat.title || "ohne Titel"}`;

  const members = allMembers(work);
  const strip = $("#media-strip");
  strip.innerHTML =
    members
      .map((m) => {
        const sel = state.selectedAsset && state.selectedAsset.asset_id === m.asset_id ? "selected" : "";
        const frontal = m.asset_id === pres.frontal_asset_id || m.role === "frontal";
        const url = mediaUrl(m.path);
        const preview = isVideoMember(m)
          ? `<video muted preload="metadata" src="${url}#t=0.1"></video>`
          : `<img loading="lazy" alt="" src="${url}" />`;
        return `<button type="button" class="media-card ${sel}" data-aid="${escapeHtml(m.asset_id)}">
          <div class="preview">${preview}</div>
          <div class="file">${escapeHtml(m.asset_id)}${frontal ? " · frontal" : ""}<br/>${escapeHtml(m.role || "")}</div>
        </button>`;
      })
      .join("") || `<p class="empty">Keine Medien</p>`;

  $$(".media-card", strip).forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedAsset = members.find((m) => m.asset_id === btn.dataset.aid) || null;
      renderDetail(work);
    });
  });

  const m = state.selectedAsset;
  const cap = work.capture || {};
  const device = cap.device || {};

  $("#f-id").value = work.work_id || "";
  $("#f-title").value = cat.title || "";
  $("#f-year").value = workYear(work);
  $("#f-technique").value = workTechnique(work);
  $("#f-work-group").value = cat.work_group || "";
  $("#f-desc").value = cat.description || "";
  $("#f-keywords").value = (cat.keywords || []).join(", ");
  $("#f-also").value = (work.also_on || []).join(", ");
  $("#f-frontal").value = pres.frontal_asset_id || "";
  $("#f-notes").value = (work.enrichment && work.enrichment.notes) || "";
  $("#f-file").value = m ? `${m.asset_id} · ${m.path || ""}` : "";
  $("#f-datetime").value = cap.datetime || "";
  $("#f-gps").value = gpsString(cap.location);
  $("#f-camera").value = [device.make, device.model].filter(Boolean).join(" ") || "";
  $("#exif-json").textContent = JSON.stringify(memberExif(work, m), null, 2);
}

function parseGps(raw) {
  if (!raw) return null;
  const parts = raw.split(/[,\s]+/).filter(Boolean);
  if (parts.length < 2) return null;
  const lat = Number(parts[0]);
  const lon = Number(parts[1]);
  if (Number.isNaN(lat) || Number.isNaN(lon)) return null;
  return { lat, lon };
}

async function saveWork(extra = {}) {
  const id = $("#f-id").value;
  const payload = {
    work_id: id,
    title: $("#f-title").value.trim(),
    description: $("#f-desc").value,
    keywords: $("#f-keywords").value
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean),
    also_on: $("#f-also").value
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean),
    work_group: $("#f-work-group").value.trim(),
    year: $("#f-year").value.trim(),
    technique: $("#f-technique").value.trim(),
    notes: $("#f-notes").value,
    frontal_asset_id: $("#f-frontal").value.trim() || null,
    capture: {
      datetime: $("#f-datetime").value.trim() || null,
      location: parseGps($("#f-gps").value.trim()),
      device_text: $("#f-camera").value.trim() || null,
    },
    ...extra,
  };
  try {
    const res = await api("/api/work", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    const updated = res.work;
    const idx = state.works.findIndex((w) => w.work_id === id);
    if (idx >= 0) state.works[idx] = updated;
    renderDetail(updated);
    flash("Gespeichert");
  } catch (err) {
    flash(`Fehler: ${err.message}`);
  }
}

function renderBoard() {
  const plan = state.plan;
  if (!plan) {
    $("#panel-project").innerHTML = `<p class="empty">Kein Plan geladen.</p>`;
    return;
  }

  const phases = (plan.phases || [])
    .map(
      (p) => `<div class="lane">
      <h3><span class="${statusClass(p.status)}">${escapeHtml(p.status)}</span> ${escapeHtml(p.id)}</h3>
      <div class="item"><strong>${escapeHtml(p.title)}</strong><p>${escapeHtml(p.goal || "")}</p></div>
    </div>`
    )
    .join("");

  const milestones = (plan.milestones || [])
    .map(
      (m) => `<div class="item">
      <div class="id">${escapeHtml(m.id)} · ${escapeHtml(m.phase || "")}</div>
      <p><span class="${statusClass(m.status)}">${escapeHtml(m.status)}</span> ${escapeHtml(m.title)}</p>
    </div>`
    )
    .join("");

  const tests = (plan.test_phases || [])
    .map(
      (t) => `<div class="item">
      <div class="id">${escapeHtml(t.id)}</div>
      <p><span class="${statusClass(t.status)}">${escapeHtml(t.status)}</span> ${escapeHtml(t.title)}</p>
      <ul>${(t.checks || []).map((c) => `<li>${escapeHtml(c)}</li>`).join("")}</ul>
    </div>`
    )
    .join("");

  const todos = (plan.todos || [])
    .map(
      (t) => `<div class="item">
      <div class="id">${escapeHtml(t.id)} · ${escapeHtml(t.phase || "")}</div>
      <p><span class="${statusClass(t.status)}">${escapeHtml(t.status)}</span> ${escapeHtml(t.title)}</p>
    </div>`
    )
    .join("");

  const learnings = (plan.learnings || [])
    .map(
      (l) => `<div class="learning">
      <div class="when">${escapeHtml(l.date || "")} · ${escapeHtml(l.id)}</div>
      <strong>${escapeHtml(l.title)}</strong>
      <p>${escapeHtml(l.text)}</p>
    </div>`
    )
    .join("");

  const constants = Object.entries(plan.constants || {})
    .map(([k, v]) => `<dt>${escapeHtml(k)}</dt><dd><code>${escapeHtml(String(v))}</code></dd>`)
    .join("");

  $("#panel-project").innerHTML = `
    <div class="board-section">
      <h2>Nordstern</h2>
      <p>${escapeHtml(plan.north_star || "")}</p>
      <p class="motif-meta">Stand ${escapeHtml(plan.updated || "")}</p>
    </div>
    <div class="board-section">
      <h2>Phasen</h2>
      <div class="lanes">${phases}</div>
    </div>
    <div class="board-section">
      <h2>Milestones</h2>
      ${milestones || "<p class='empty'>—</p>"}
    </div>
    <div class="board-section">
      <h2>Testphasen</h2>
      ${tests || "<p class='empty'>—</p>"}
    </div>
    <div class="board-section">
      <h2>Todos</h2>
      ${todos || "<p class='empty'>—</p>"}
    </div>
    <div class="board-section">
      <h2>Learnings</h2>
      ${learnings || "<p class='empty'>—</p>"}
    </div>
    <div class="board-section constants">
      <h2>Konstanten</h2>
      <dl>${constants}</dl>
    </div>
    <div class="board-section">
      <h2>Reports & Tickets</h2>
      <p class="motif-meta">Aus dem Repo (catalog/docs/reports, catalog/board/tickets).</p>
      <div id="reports-list"></div>
      <div id="tickets-list" style="margin-top:1rem"></div>
    </div>
  `;
  loadReports();
  loadTickets();
}

async function loadReports() {
  try {
    const reports = await api("/api/reports");
    const el = $("#reports-list");
    if (!el) return;
    if (!reports.length) {
      el.innerHTML = `<p class="empty">Keine Reports.</p>`;
      return;
    }
    el.innerHTML = `<h3 style="font-size:0.85rem;color:var(--studio-ink-soft)">Reports</h3>` +
      reports
        .map(
          (r) => `<div class="item"><div class="id">${escapeHtml(r.path)}</div>
          <p><a href="/api/file?path=${encodeURIComponent(r.path)}" target="_blank" rel="noopener">${escapeHtml(r.name)}</a></p></div>`
        )
        .join("");
  } catch {
    /* optional */
  }
}

async function loadTickets() {
  try {
    const tickets = await api("/api/tickets");
    const el = $("#tickets-list");
    if (!el) return;
    if (!tickets.length) return;
    el.innerHTML =
      `<h3 style="font-size:0.85rem;color:var(--studio-ink-soft)">Tickets</h3>` +
      tickets
        .map(
          (t) => `<div class="item"><div class="id">${escapeHtml(t.id)}</div>
          <p><a href="/api/file?path=${encodeURIComponent(t.path)}" target="_blank" rel="noopener">${escapeHtml(t.title || t.id)}</a>
          ${t.status ? ` · <span class="${statusClass(t.status)}">${escapeHtml(t.status)}</span>` : ""}</p></div>`
        )
        .join("");
  } catch {
    /* optional */
  }
}

async function boot() {
  $$(".nav button").forEach((btn) => {
    btn.addEventListener("click", () => setView(btn.dataset.view));
  });
  $("#search").addEventListener("input", (e) => {
    state.filter = e.target.value;
    renderCatalog();
  });
  $("#btn-back").addEventListener("click", closeDetail);
  $("#btn-save").addEventListener("click", () => saveWork());
  $("#btn-set-frontal").addEventListener("click", () => {
    if (!state.selectedAsset) {
      flash("Medium wählen");
      return;
    }
    $("#f-frontal").value = state.selectedAsset.asset_id;
    saveWork({ set_frontal: state.selectedAsset.asset_id });
  });
  $("#btn-reload").addEventListener("click", async () => {
    await loadData();
    flash("Neu geladen");
  });

  await loadData();
  setView("catalog");
}

async function loadData() {
  const [catalog, plan, info] = await Promise.all([
    api("/api/catalog"),
    api("/api/plan"),
    api("/api/info"),
  ]);
  state.works = catalog.works || [];
  state.plan = plan;
  $("#info-root").textContent = info.data_root || "—";
  $("#info-catalog").textContent = info.catalog_path || "—";
  $("#info-count").textContent = String(state.works.length);
  renderCatalog();
  renderBoard();
  if (state.selectedId) {
    const w = state.works.find((x) => x.work_id === state.selectedId);
    if (w) renderDetail(w);
  }
}

boot().catch((err) => {
  flash(`Startfehler: ${err.message}`);
  console.error(err);
});
