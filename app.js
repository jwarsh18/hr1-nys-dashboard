const ALIGNMENT_LABELS = {
  consistent: "Consistent",
  inconsistent: "Inconsistent",
  needs_clarification: "Needs Clarification",
  pending_guidance: "Pending CMS Guidance",
};

let allRows = [];
let filteredRows = [];
let sortKey = "id";
let sortDir = "asc";
let selectedId = null;

async function loadData() {
  let decisionsData;
  let comparisonsData;
  if (window.DASHBOARD_DATA) {
    decisionsData = window.DASHBOARD_DATA.decisions;
    comparisonsData = window.DASHBOARD_DATA.comparisons;
  } else {
    const [decisionsRes, comparisonsRes] = await Promise.all([
      fetch("data/decisions.json"),
      fetch("data/comparisons.json"),
    ]);
    decisionsData = await decisionsRes.json();
    comparisonsData = await comparisonsRes.json();
  }

  const comparisonMap = Object.fromEntries(
    comparisonsData.comparisons.map((c) => [c.id, c])
  );

  allRows = decisionsData.decisions.map((d) => ({
    ...d,
    comparison: comparisonMap[d.id] || {},
    alignment: comparisonMap[d.id]?.alignment || "needs_clarification",
  }));

  const meta = decisionsData.meta;
  document.getElementById("client-name").textContent = meta.client;
  document.getElementById("tracker-date").textContent = formatDate(meta.trackerDate);
  const ifrLink = document.getElementById("ifr-link");
  ifrLink.href = meta.ifrUrl;

  const deadline = new Date("2027-01-01T00:00:00");
  const today = new Date();
  const days = Math.max(0, Math.ceil((deadline - today) / (1000 * 60 * 60 * 24)));
  document.getElementById("days-remaining").textContent = `${days} days`;

  populateFilters();
  applyFilters();
}

function formatDate(iso) {
  if (!iso) return "";
  const [y, m, d] = iso.split("-");
  return `${Number(m)}/${Number(d)}/${y}`;
}

function populateFilters() {
  const provisions = [...new Set(allRows.map((r) => r.provision).filter(Boolean))].sort();
  const categories = [...new Set(allRows.map((r) => r.category).filter(Boolean))].sort();
  const statuses = [...new Set(allRows.map((r) => r.decisionStatus).filter(Boolean))].sort();

  fillSelect("filter-provision", provisions);
  fillSelect("filter-category", categories);
  fillSelect("filter-status", statuses);
}

function fillSelect(id, options) {
  const sel = document.getElementById(id);
  const current = sel.value;
  const first = sel.options[0];
  sel.innerHTML = "";
  sel.appendChild(first);
  options.forEach((opt) => {
    const o = document.createElement("option");
    o.value = opt;
    o.textContent = opt.length > 60 ? opt.slice(0, 57) + "..." : opt;
    o.title = opt;
    sel.appendChild(o);
  });
  if ([...sel.options].some((o) => o.value === current)) sel.value = current;
}

function applyFilters() {
  const provision = document.getElementById("filter-provision").value;
  const category = document.getElementById("filter-category").value;
  const alignment = document.getElementById("filter-alignment").value;
  const status = document.getElementById("filter-status").value;
  const search = document.getElementById("filter-search").value.trim().toLowerCase();

  filteredRows = allRows.filter((r) => {
    if (provision && r.provision !== provision) return false;
    if (category && r.category !== category) return false;
    if (alignment && r.alignment !== alignment) return false;
    if (status && r.decisionStatus !== status) return false;
    if (search) {
      const hay = [
        r.id,
        r.provision,
        r.category,
        r.subCategory,
        r.description,
        r.decisionDetails,
        r.rationale,
      ]
        .join(" ")
        .toLowerCase();
      if (!hay.includes(search)) return false;
    }
    return true;
  });

  sortRows();
  updateKpis();
  renderTable();
}

function sortRows() {
  filteredRows.sort((a, b) => {
    let av = a[sortKey] ?? "";
    let bv = b[sortKey] ?? "";
    if (sortKey === "id") {
      av = parseId(av);
      bv = parseId(bv);
      return sortDir === "asc" ? av - bv : bv - av;
    }
    av = String(av).toLowerCase();
    bv = String(bv).toLowerCase();
    if (av < bv) return sortDir === "asc" ? -1 : 1;
    if (av > bv) return sortDir === "asc" ? 1 : -1;
    return 0;
  });
}

function parseId(id) {
  const m = String(id).match(/(\d+)\s*$/);
  return m ? parseInt(m[1], 10) : 0;
}

function updateKpis() {
  const counts = {
    consistent: 0,
    inconsistent: 0,
    needs_clarification: 0,
    pending_guidance: 0,
  };
  filteredRows.forEach((r) => {
    if (counts[r.alignment] !== undefined) counts[r.alignment]++;
  });
  document.getElementById("count-consistent").textContent = counts.consistent;
  document.getElementById("count-inconsistent").textContent = counts.inconsistent;
  document.getElementById("count-clarify").textContent = counts.needs_clarification;
  document.getElementById("count-pending").textContent = counts.pending_guidance;

  document.querySelectorAll(".kpi-card").forEach((card) => {
    const f = card.dataset.filter;
    const active = document.getElementById("filter-alignment").value === f;
    card.classList.toggle("active", active);
  });
}

function rowClass(r) {
  if (r.source === "pending_guidance") return "row-pending";
  if (r.decisionStatus === "Complete") return "row-complete";
  if (r.decisionStatus === "In Progress") return "row-progress";
  return "";
}

function renderTable() {
  const tbody = document.getElementById("table-body");
  tbody.innerHTML = filteredRows
    .map(
      (r) => `
    <tr class="${rowClass(r)} ${r.id === selectedId ? "selected" : ""}" data-id="${escapeAttr(r.id)}">
      <td class="cell-id">${escapeHtml(r.id)}</td>
      <td class="cell-provision">${escapeHtml(shorten(r.provision, 50))}</td>
      <td class="cell-decision">
        <div class="desc">${escapeHtml(shorten(r.description, 120))}</div>
        ${r.subCategory ? `<div class="sub">${escapeHtml(r.subCategory)}</div>` : ""}
      </td>
      <td><span class="status-pill">${escapeHtml(shorten(r.decisionStatus, 40))}</span></td>
      <td><span class="badge badge-${r.alignment}">${ALIGNMENT_LABELS[r.alignment]}</span></td>
    </tr>`
    )
    .join("");

  document.getElementById("table-footer").textContent =
    `Showing ${filteredRows.length} of ${allRows.length} decisions`;

  document.querySelectorAll(".matrix-table th").forEach((th) => {
    th.classList.remove("sorted-asc", "sorted-desc");
    if (th.dataset.sort === sortKey) {
      th.classList.add(sortDir === "asc" ? "sorted-asc" : "sorted-desc");
    }
  });
}

function openDetail(id) {
  const r = allRows.find((x) => x.id === id);
  if (!r) return;
  selectedId = id;
  renderTable();

  const c = r.comparison;
  const clientText = [r.decisionDetails, r.rationale].filter(Boolean).join("\n\n") || r.description;
  const askedCms = r.askedCms
    ? `<p><strong>Asked CMS directly?</strong> ${escapeHtml(r.askedCms)}</p>`
    : "";

  document.getElementById("detail-content").innerHTML = `
    <div class="detail-header">
      <h2>${escapeHtml(r.id)}</h2>
      <div class="detail-meta">${escapeHtml(r.provision)} · ${escapeHtml(r.category)}${
    r.subCategory ? " · " + escapeHtml(r.subCategory) : ""
  }</div>
    </div>
    <div class="detail-columns">
      <div class="detail-block">
        <h3>Client Decision</h3>
        <p><strong>Status:</strong> ${escapeHtml(r.decisionStatus)}</p>
        ${r.decisionOwner ? `<p><strong>Owner:</strong> ${escapeHtml(r.decisionOwner)}</p>` : ""}
        ${r.decisionDate ? `<p><strong>Date:</strong> ${escapeHtml(r.decisionDate)}</p>` : ""}
        <div class="text">${escapeHtml(clientText)}</div>
        ${askedCms}
      </div>
      <div class="detail-block cms">
        <h3>CMS Guidance (IFR)</h3>
        <div class="cms-citation">${escapeHtml(c.cmsCitation || "")}</div>
        <div class="text">${escapeHtml(c.cmsExcerpt || "")}</div>
        <p style="margin-top:0.75rem;font-size:0.8125rem;">
          <a href="${escapeAttr(c.ifrUrl || "#")}" target="_blank" rel="noopener">View full IFR on Federal Register</a>
        </p>
      </div>
    </div>
    <div class="alignment-box ${r.alignment}">
      <h3>Alignment: ${ALIGNMENT_LABELS[r.alignment]}</h3>
      <p>${escapeHtml(c.rationale || "")}</p>
    </div>
  `;

  document.getElementById("detail-panel").classList.remove("hidden");
  document.getElementById("detail-panel").setAttribute("aria-hidden", "false");
  document.getElementById("overlay").classList.remove("hidden");
}

function closeDetail() {
  selectedId = null;
  document.getElementById("detail-panel").classList.add("hidden");
  document.getElementById("detail-panel").setAttribute("aria-hidden", "true");
  document.getElementById("overlay").classList.add("hidden");
  renderTable();
}

function exportCsv() {
  const headers = [
    "ID",
    "Provision",
    "Category",
    "Sub-category",
    "Decision Description",
    "Decision Status",
    "Alignment",
    "Alignment Rationale",
    "CMS Citation",
  ];
  const lines = [headers.join(",")];
  filteredRows.forEach((r) => {
    const c = r.comparison;
    lines.push(
      [
        r.id,
        r.provision,
        r.category,
        r.subCategory,
        r.description,
        r.decisionStatus,
        ALIGNMENT_LABELS[r.alignment],
        c.rationale,
        c.cmsCitation,
      ]
        .map(csvCell)
        .join(",")
    );
  });
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "hr1-compliance-export.csv";
  a.click();
}

function csvCell(v) {
  const s = String(v ?? "").replace(/"/g, '""');
  return `"${s}"`;
}

function escapeHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function escapeAttr(s) {
  return escapeHtml(s).replace(/'/g, "&#39;");
}

function shorten(s, n) {
  s = String(s ?? "");
  return s.length > n ? s.slice(0, n - 1) + "…" : s;
}

document.getElementById("filter-provision").addEventListener("change", applyFilters);
document.getElementById("filter-category").addEventListener("change", applyFilters);
document.getElementById("filter-alignment").addEventListener("change", applyFilters);
document.getElementById("filter-status").addEventListener("change", applyFilters);
document.getElementById("filter-search").addEventListener("input", applyFilters);

document.getElementById("clear-filters").addEventListener("click", () => {
  document.getElementById("filter-provision").value = "";
  document.getElementById("filter-category").value = "";
  document.getElementById("filter-alignment").value = "";
  document.getElementById("filter-status").value = "";
  document.getElementById("filter-search").value = "";
  applyFilters();
});

document.querySelectorAll(".kpi-card").forEach((card) => {
  card.addEventListener("click", () => {
    const f = card.dataset.filter;
    const sel = document.getElementById("filter-alignment");
    sel.value = sel.value === f ? "" : f;
    applyFilters();
  });
});

document.querySelectorAll(".matrix-table th[data-sort]").forEach((th) => {
  th.addEventListener("click", () => {
    const key = th.dataset.sort;
    if (sortKey === key) sortDir = sortDir === "asc" ? "desc" : "asc";
    else {
      sortKey = key;
      sortDir = "asc";
    }
    sortRows();
    renderTable();
  });
});

document.getElementById("table-body").addEventListener("click", (e) => {
  const tr = e.target.closest("tr[data-id]");
  if (tr) openDetail(tr.dataset.id);
});

document.getElementById("close-panel").addEventListener("click", closeDetail);
document.getElementById("overlay").addEventListener("click", closeDetail);
document.getElementById("export-btn").addEventListener("click", exportCsv);

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeDetail();
});

loadData().catch((err) => {
  document.getElementById("table-body").innerHTML = `<tr><td colspan="5">Failed to load data: ${escapeHtml(err.message)}. Open via a local server or ensure data/ JSON files exist.</td></tr>`;
});
