// ── Constants ─────────────────────────────────────────────────────────────────

const DRIVER_META = {
  oil:         { label: "Oil & Energy",       icon: "🛢️" },
  geopolitics: { label: "Geopolitics",        icon: "🌍" },
  commodities: { label: "Commodities",        icon: "⚙️" },
  currency:    { label: "FX / USD-INR",       icon: "💱" },
};

const DRIVER_ORDER = ["oil", "geopolitics", "commodities", "currency"];

// Normalise whatever string Claude returns to a known driver id
const DRIVER_LABEL_TO_ID = {
  "oil & energy prices": "oil",
  "oil & energy":        "oil",
  "oil":                 "oil",
  "energy":              "oil",
  "geopolitical tensions": "geopolitics",
  "geopolitics":           "geopolitics",
  "broad commodity cycle": "commodities",
  "commodities":           "commodities",
  "commodity":             "commodities",
  "usd/inr & fx rates":    "currency",
  "fx / usd-inr":          "currency",
  "currency":              "currency",
  "fx":                    "currency",
  "exchange rate":         "currency",
};

function normaliseDriver(raw) {
  if (!raw) return raw;
  const key = raw.toLowerCase().trim();
  return DRIVER_LABEL_TO_ID[key] || raw;
}

// ── State ─────────────────────────────────────────────────────────────────────

let heatmapData = null;       // full HeatmapResponse
let activeCell  = null;       // { macro_driver, sector }

// ── Utilities ─────────────────────────────────────────────────────────────────

function escapeHtml(text) {
  const el = document.createElement("span");
  el.textContent = text ?? "";
  return el.innerHTML;
}

function scoreClass(score) {
  if (score >= 2)  return "score-p2";
  if (score === 1) return "score-p1";
  if (score === 0) return "score-0";
  if (score === -1) return "score-n1";
  return "score-n2";
}

function scoreArrow(score) {
  if (score >= 2)  return "+2";
  if (score === 1) return "+1";
  if (score === 0) return " 0";
  if (score === -1) return "−1";
  return "−2";
}

function sentimentColor(s) {
  return s === "up" ? "var(--up)" : s === "dn" ? "var(--dn)" : s === "amber" ? "var(--amber)" : "var(--nt)";
}

// ── Loading / Error ───────────────────────────────────────────────────────────

function setLoading(show) {
  document.getElementById("hm-loading").classList.toggle("hidden", !show);
}

function showError(msg) {
  const el = document.getElementById("hm-error");
  el.hidden = !msg;
  el.textContent = msg || "";
}

// ── Render heatmap table ──────────────────────────────────────────────────────

function renderGrid(data) {
  const wrap = document.getElementById("hm-grid-wrap");
  const sectors = data.sectors;

  // Build lookup map: "driver|sector" → cell (normalise driver id)
  const lookup = {};
  for (const c of data.cells) {
    const driverId = normaliseDriver(c.macro_driver);
    lookup[`${driverId}|${c.sector}`] = { ...c, macro_driver: driverId };
  }

  let html = '<table class="hm-table"><thead><tr>';

  // Top-left corner cell (empty)
  html += '<th style="min-width:130px"></th>';

  // Sector column headers (rotated)
  for (const sector of sectors) {
    html += `<th class="hm-sector-header"><span>${escapeHtml(sector)}</span></th>`;
  }
  html += "</tr></thead><tbody>";

  // One row per macro driver
  for (const driverId of DRIVER_ORDER) {
    const meta = DRIVER_META[driverId] || { label: driverId, icon: "📌" };
    html += "<tr>";

    // Driver label
    html += `<td class="hm-driver-label">
      <span class="hm-driver-icon">${meta.icon}</span>${escapeHtml(meta.label)}
    </td>`;

    // One cell per sector
    for (const sector of sectors) {
      const cell = lookup[`${driverId}|${sector}`];
      if (!cell) {
        html += `<td class="hm-cell score-0"><div class="hm-cell-score">—</div></td>`;
        continue;
      }

      const cls   = scoreClass(cell.score);
      const arrow = scoreArrow(cell.score);
      const isActive = activeCell &&
        activeCell.macro_driver === driverId &&
        activeCell.sector === sector ? "active" : "";

      // Abbreviate stocks display
      const stocksShort = (cell.key_stocks || "")
        .split(/[,·]/)
        .map(s => s.trim())
        .filter(Boolean)
        .slice(0, 2)
        .join(" · ");

      html += `<td class="hm-cell ${cls} ${isActive}"
          data-driver="${escapeHtml(driverId)}"
          data-sector="${escapeHtml(sector)}"
          title="${escapeHtml(cell.rationale)}">
        <div class="hm-cell-score">${escapeHtml(arrow)}</div>
        <div class="hm-cell-badge">${escapeHtml(cell.badge_label)}</div>
        <div class="hm-cell-stocks">${escapeHtml(stocksShort)}</div>
      </td>`;
    }

    html += "</tr>";
  }

  html += "</tbody></table>";
  wrap.innerHTML = html;

  // Attach click listeners
  wrap.querySelectorAll(".hm-cell[data-driver]").forEach(td => {
    td.addEventListener("click", () => {
      const driverId = td.dataset.driver;
      const sector   = td.dataset.sector;
      const key      = `${driverId}|${sector}`;
      const cell     = lookup[key];
      if (!cell) return;
      openDetail(cell);
    });
  });
}

// ── Detail panel ──────────────────────────────────────────────────────────────

function openDetail(cell) {
  activeCell = { macro_driver: cell.macro_driver, sector: cell.sector };

  // Re-render grid to update active highlight without full reload
  if (heatmapData) renderGrid(heatmapData);

  const panel = document.getElementById("hm-detail");
  panel.hidden = false;

  const driverMeta = DRIVER_META[cell.macro_driver] || { label: cell.macro_driver, icon: "📌" };
  document.getElementById("hm-detail-title").textContent =
    `${driverMeta.icon}  ${driverMeta.label}  ×  ${cell.sector}`;
  document.getElementById("hm-detail-sub").textContent =
    `Impact score: ${scoreArrow(cell.score)}  ·  ${cell.badge_label}`;

  const scoreColor = sentimentColor(cell.sentiment);
  const barPct     = ((cell.score + 2) / 4) * 100;   // map -2..+2 → 0..100%

  const stocks = (cell.key_stocks || "")
    .split(/[,·]/)
    .map(s => s.trim())
    .filter(Boolean);

  const stockChips = stocks
    .map(s => `<span class="hm-detail-stock-chip">${escapeHtml(s)}</span>`)
    .join("");

  document.getElementById("hm-detail-body").innerHTML = `
    <div class="hm-detail-score-row">
      <div class="hm-detail-score-num" style="color:${scoreColor}">${escapeHtml(scoreArrow(cell.score))}</div>
      <span class="badge badge-${cell.sentiment}" style="align-self:center">${escapeHtml(cell.badge_label)}</span>
    </div>

    <div>
      <div class="hm-detail-section-label">Score intensity</div>
      <div class="hm-score-bar-wrap">
        <span style="font-size:9px;font-family:var(--mono);color:var(--dn);width:18px">−2</span>
        <div class="hm-score-bar-track">
          <div class="hm-score-bar-fill"
               style="width:${barPct}%;background:${scoreColor}"></div>
        </div>
        <span style="font-size:9px;font-family:var(--mono);color:var(--up);width:18px;text-align:right">+2</span>
      </div>
    </div>

    <div>
      <div class="hm-detail-section-label">Rationale</div>
      <div class="hm-detail-rationale">${escapeHtml(cell.rationale)}</div>
    </div>

    ${stocks.length ? `
    <div>
      <div class="hm-detail-section-label">Key stocks</div>
      <div class="hm-detail-stocks">${stockChips}</div>
    </div>` : ""}
  `;
}

function closeDetail() {
  activeCell = null;
  document.getElementById("hm-detail").hidden = true;
  if (heatmapData) renderGrid(heatmapData);
}

// ── Fetch & init ──────────────────────────────────────────────────────────────

async function loadHeatmap() {
  setLoading(true);
  showError("");

  // Show skeleton while loading
  const wrap = document.getElementById("hm-grid-wrap");
  wrap.innerHTML = `<div style="display:flex;flex-direction:column;gap:6px;padding:8px 0">
    ${[0,1,2,3].map(() => `
      <div style="display:flex;gap:4px;align-items:center">
        <div style="width:130px;height:20px;border-radius:4px;background:var(--s2);animation:skeleton-pulse 1.4s infinite;flex-shrink:0"></div>
        ${Array(12).fill(0).map(() =>
          `<div class="hm-skeleton-cell"></div>`
        ).join("")}
      </div>`).join("")}
  </div>`;

  try {
    const res = await fetch("/api/heatmap");
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error ${res.status}`);
    }
    heatmapData = await res.json();

    document.getElementById("hm-timestamp").textContent = heatmapData.generated_at_ist || "";
    renderGrid(heatmapData);
  } catch (err) {
    showError(`Failed to load heatmap: ${err.message}`);
    wrap.innerHTML = "";
  } finally {
    setLoading(false);
  }
}

// ── Wire up buttons ───────────────────────────────────────────────────────────

document.getElementById("hm-refresh-btn")
  .addEventListener("click", () => { closeDetail(); loadHeatmap(); });

document.getElementById("hm-detail-close")
  .addEventListener("click", closeDetail);

// ── Boot ──────────────────────────────────────────────────────────────────────
loadHeatmap();
