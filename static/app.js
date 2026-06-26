const SENTIMENT_COLOR = {
  up: "var(--up)",
  dn: "var(--dn)",
  amber: "var(--amber)",
  nt: "var(--nt)",
};

const MACRO_DRIVERS = [
  { id: "oil",         label: "Oil" },
  { id: "geopolitics", label: "Geopolitics" },
  { id: "commodities", label: "Commodities" },
  { id: "currency",    label: "FX / Rates" },
];

let selectedMacroDriver = "oil";
let candidates = [];
let selectedTriggerIndex = 0;
let mapLoadToken = 0;

// ── Utilities ────────────────────────────────────────────────────────────────

function escapeHtml(text) {
  const el = document.createElement("span");
  el.textContent = text ?? "";
  return el.innerHTML;
}

function badge(cls, label) {
  return `<span class="badge badge-${cls}">${escapeHtml(label)}</span>`;
}

function sectionLabel(left, right) {
  const rightPart = right
    ? `<div class="section-label-text">${escapeHtml(right)}</div><div class="section-label-line"></div>`
    : "";
  return `<div class="section-label">
    <div class="section-label-text">${escapeHtml(left)}</div>
    <div class="section-label-line"></div>
    ${rightPart}
  </div>`;
}

function formatPublished(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleString("en-IN", {
      timeZone: "Asia/Kolkata",
      month: "short", day: "numeric",
      hour: "numeric", minute: "2-digit",
    });
  } catch { return String(iso); }
}

async function apiError(res) {
  const body = await res.json().catch(() => ({}));
  const detail = body.detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg).join("; ");
  return detail || `API error ${res.status}`;
}

// ── Loading / Error ───────────────────────────────────────────────────────────

function setOverlayLoading(show, message) {
  const overlay = document.getElementById("loading");
  overlay.classList.toggle("hidden", !show);
  if (message) overlay.querySelector(".loading-text").innerHTML = message;
}

function setBentoLoading(message) {
  document.getElementById("bento").innerHTML = `
    <div class="bento-loading">
      <div class="bento-spinner"></div>
      <div class="bento-loading-text">${message}</div>
    </div>`;
}

function showError(message) {
  const el = document.getElementById("error");
  el.hidden = !message;
  el.textContent = message || "";
}

// ── Driver pills ──────────────────────────────────────────────────────────────

function renderDriverPills() {
  const container = document.getElementById("driver-pills");
  if (!container) return;
  container.innerHTML = MACRO_DRIVERS.map((d) => {
    const sel = d.id === selectedMacroDriver ? "selected" : "";
    return `<button type="button" class="driver-pill ${sel}" data-id="${d.id}">${escapeHtml(d.label)}</button>`;
  }).join("");

  container.querySelectorAll(".driver-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.id === selectedMacroDriver) return;
      selectedMacroDriver = btn.dataset.id;
      selectedTriggerIndex = 0;
      renderDriverPills();
      refreshAll();
    });
  });
}

// ── Sidebar headline list ─────────────────────────────────────────────────────

function renderTriggerPicker() {
  const list = document.getElementById("trigger-candidates-list");
  if (!list) return;

  list.innerHTML = candidates.map((c) => {
    const sel = c.index === selectedTriggerIndex ? "selected" : "";
    const meta = [c.source, formatPublished(c.published_at)].filter(Boolean).join(" · ");
    return `<button type="button" class="trigger-candidate ${sel}" data-index="${c.index}">
      <div class="trigger-candidate-rank">#${c.index + 1} · Macro headline</div>
      <div class="trigger-candidate-title">${escapeHtml(c.title)}</div>
      <div class="trigger-candidate-summary">${escapeHtml(c.summary || "No summary available.")}</div>
      <div class="trigger-candidate-meta">${escapeHtml(meta)}</div>
    </button>`;
  }).join("");

  list.querySelectorAll(".trigger-candidate").forEach((btn) => {
    btn.addEventListener("click", () => {
      const index = Number(btn.dataset.index);
      if (index === selectedTriggerIndex) return;
      selectedTriggerIndex = index;
      renderTriggerPicker();
      loadMacroMap(index);
    });
  });
}

async function loadTriggerCandidates() {
  setOverlayLoading(true, "Loading top macro headlines…");
  showError("");

  try {
    const res = await fetch(`/api/trigger-candidates?macro_driver=${selectedMacroDriver}`);
    if (!res.ok) throw new Error(await apiError(res));
    const data = await res.json();
    candidates = data.candidates || [];
    if (!candidates.length) throw new Error("No headlines returned for this theme");
    if (selectedTriggerIndex >= candidates.length) selectedTriggerIndex = 0;
    renderTriggerPicker();
    return true;
  } catch (err) {
    showError(`Headlines: ${err.message}`);
    return false;
  } finally {
    setOverlayLoading(false);
  }
}

// ── Bento tile renderers ──────────────────────────────────────────────────────

function renderTrigger(t) {
  const badges = (t.badges || []).map((b) => badge(b.variant, b.label)).join("");
  const sources = (t.source_domains || []).length
    ? badge("nt", t.source_domains.join(" · ")) : "";
  return `<div class="tile trigger-tile c4">
    <div class="trigger-source"><span>⚡</span> Macro trigger · ${escapeHtml(t.category)}</div>
    <span class="trigger-icon">${t.icon || "🌍"}</span>
    <div class="trigger-event">${escapeHtml(t.headline)}</div>
    <div class="trigger-detail">${escapeHtml(t.detail)}</div>
    <div style="display:flex;gap:6px;flex-wrap:wrap;">${badges}${sources}</div>
  </div>`;
}

function renderSignals(signals) {
  const rows = signals.map((s) => {
    const c = SENTIMENT_COLOR[s.sentiment] || "var(--t1)";
    return `<div class="signal-row">
      <div><div class="signal-name">${escapeHtml(s.name)}</div><div class="signal-sub">${escapeHtml(s.subtitle)}</div></div>
      <div style="text-align:right">
        <div class="signal-val" style="color:${c}">${escapeHtml(s.value)}</div>
        <div class="signal-chg" style="color:${c}">${escapeHtml(s.change)}</div>
      </div>
    </div>`;
  }).join("");
  return `<div class="tile c5"><div class="tile-eyebrow">Global signals <div class="eyebrow-line"></div></div>${rows}</div>`;
}

function renderCurrency(c) {
  const cColor = SENTIMENT_COLOR[c.sentiment] || "var(--t1)";
  return `<div class="tile c3">
    <div class="tile-eyebrow">Currency <div class="eyebrow-line"></div></div>
    <div class="currency-row">
      <div class="currency-from"><div class="curr-code">${escapeHtml(c.from_code)}</div><div class="curr-val">${escapeHtml(c.from_value)}</div></div>
      <div>→</div>
      <div class="currency-to"><div class="curr-code">${escapeHtml(c.to_code)}</div><div class="curr-val" style="color:${cColor}">${escapeHtml(c.to_value)}</div></div>
    </div>
    ${badge(c.sentiment, c.badge_label)}
    <div class="tile-label" style="margin-top:10px">${escapeHtml(c.narrative)}</div>
  </div>`;
}

function renderPositionImpacts(items, eyebrow, emptyHint) {
  if (!items?.length) {
    return `<div class="tile c6"><div class="tile-eyebrow">${escapeHtml(eyebrow)} <div class="eyebrow-line"></div></div>
      <div class="tile-label">${escapeHtml(emptyHint)}</div></div>`;
  }
  const rows = items.map((h) => `<div class="holding-impact-row">
    <div class="hir-icon">${escapeHtml(h.symbol.slice(0, 4))}</div>
    <div class="hir-body">
      <div class="hir-name">${escapeHtml(h.position_label)}</div>
      <div class="hir-text">${escapeHtml(h.analysis)}</div>
    </div>
    <div class="hir-badge">${badge(h.badge_variant, h.badge_label)}</div>
  </div>`).join("");
  return `<div class="tile c6"><div class="tile-eyebrow">${escapeHtml(eyebrow)} <div class="eyebrow-line"></div></div>${rows}</div>`;
}

function renderHoldings(holdings) {
  return renderPositionImpacts(holdings, "Direct holdings", "Add holdings in data/sample_portfolio.json");
}

function renderWatchlistImpacts(watchlist) {
  return renderPositionImpacts(watchlist, "Watchlist", "Add watchlist symbols in data/sample_portfolio.json");
}

function renderWatchStocks(stocks) {
  const items = stocks.map((s) => {
    const cls = s.impact_sentiment === "up" ? "highlight" : s.impact_sentiment === "dn" ? "warning" : "";
    const color = SENTIMENT_COLOR[s.impact_sentiment] || "var(--t2)";
    return `<div class="stock-item ${cls}">
      <div class="si-icon">${escapeHtml(s.symbol.slice(0, 5))}</div>
      <div class="si-info"><div class="si-name">${escapeHtml(s.name)}</div><div class="si-reason">${escapeHtml(s.reason)}</div></div>
      <div style="text-align:right">
        <div class="si-impact" style="color:${color}">${escapeHtml(s.impact_label)}</div>
        <div class="si-type">${s.held ? "Held" : "Not held"}</div>
      </div>
    </div>`;
  }).join("");
  return `<div class="tile c6"><div class="tile-eyebrow">Stocks to watch today <div class="eyebrow-line"></div></div><div class="stock-list">${items}</div></div>`;
}

function renderKeyWatch(items) {
  const rows = items.map((k) => {
    const color = SENTIMENT_COLOR[k.sentiment] || "var(--t2)";
    return `<div style="display:flex;align-items:center;gap:8px;font-size:12px;color:var(--t2)">
      <span style="color:${color}">${k.icon}</span>
      ${escapeHtml(k.label)} · <strong style="color:var(--t1)">${escapeHtml(k.emphasis)}</strong>
    </div>`;
  }).join("");
  return `<div class="tile c6" style="background:var(--s2)"><div class="tile-eyebrow">Key watch <div class="eyebrow-line"></div></div><div style="display:flex;flex-direction:column;gap:6px">${rows}</div></div>`;
}

function renderCascade(nodes) {
  const chain = nodes.map((n, i) => {
    const bg = n.sentiment === "up" ? "var(--up-bg)" : n.sentiment === "dn" ? "var(--dn-bg)" : n.sentiment === "amber" ? "var(--amber-bg)" : "var(--nt-bg)";
    const bd = n.sentiment === "up" ? "var(--up-bd)" : n.sentiment === "dn" ? "var(--dn-bd)" : n.sentiment === "amber" ? "var(--amber-bd)" : "var(--nt-bd)";
    const arrow = i < nodes.length - 1 ? '<div class="chain-arrow">→</div>' : "";
    return `<div class="chain-node">
      <div class="chain-icon" style="background:${bg};border-color:${bd}">${n.icon}</div>
      <div class="chain-name">${escapeHtml(n.name)}</div>
      <div class="chain-val" style="color:${SENTIMENT_COLOR[n.sentiment]}">${escapeHtml(n.value_label)}</div>
    </div>${arrow}`;
  }).join("");
  return `<div class="tile c12" style="padding:20px 24px">
    <div class="tile-eyebrow" style="margin-bottom:16px">Cascade chain <div class="eyebrow-line"></div></div>
    <div class="chain">${chain}</div>
  </div>`;
}

function renderSectors(sectors) {
  const cells = sectors.map((s) => {
    const badgeCls = s.badge_label.includes("↑") || s.impact_level === "high" ? "up"
      : s.badge_label.includes("↓") || s.impact_level === "neg" ? "dn"
      : s.impact_level === "med" ? "amber" : "nt";
    return `<div class="sector-cell impact-${s.impact_level}">
      <div class="sc-name">${escapeHtml(s.name)}</div>
      <div class="sc-impact">${escapeHtml(s.impact)}</div>
      <div class="sc-footer"><div class="sc-stocks">${escapeHtml(s.stocks)}</div>${badge(badgeCls, s.badge_label)}</div>
    </div>`;
  }).join("");
  return `<div class="tile c7"><div class="tile-eyebrow">Sectors affected <div class="eyebrow-line"></div></div><div class="sector-grid">${cells}</div></div>`;
}

function renderPortfolioSummary(ps) {
  const total = ps.positive + ps.pressure + ps.neutral || 1;
  const pct = (n) => Math.round((n / total) * 100);
  const color = SENTIMENT_COLOR[ps.sentiment] || "var(--up)";
  return `<div class="tile impact-summary-tile" style="flex:1">
    <div class="tile-eyebrow" style="color:${color}">Portfolio impact <div class="eyebrow-line"></div></div>
    <div class="tile-val" style="color:${color};font-size:28px">${escapeHtml(ps.label)}</div>
    <div class="tile-label">${escapeHtml(ps.subtitle)}</div>
    <div class="impact-breakdown">
      <div class="ibd-row"><div class="ibd-label" style="color:var(--up)">Positive</div>
        <div class="ibd-bar"><div class="ibd-fill" style="width:${pct(ps.positive)}%;background:var(--up)"></div></div>
        <div class="ibd-val" style="color:var(--up)">${ps.positive}</div></div>
      <div class="ibd-row"><div class="ibd-label" style="color:var(--dn)">Pressure</div>
        <div class="ibd-bar"><div class="ibd-fill" style="width:${pct(ps.pressure)}%;background:var(--dn)"></div></div>
        <div class="ibd-val" style="color:var(--dn)">${ps.pressure}</div></div>
      <div class="ibd-row"><div class="ibd-label" style="color:var(--nt)">Neutral</div>
        <div class="ibd-bar"><div class="ibd-fill" style="width:${pct(ps.neutral)}%;background:var(--nt)"></div></div>
        <div class="ibd-val" style="color:var(--nt)">${ps.neutral}</div></div>
    </div>
  </div>`;
}

function renderFii(fii) {
  const bars = (fii.bar_heights || [80, 60, 45, 30, 100]).map((h, i) => {
    const isLast = i === (fii.bar_heights?.length || 5) - 1;
    const bg = isLast ? "var(--dn-bg)" : "var(--up-bg)";
    const bd = isLast ? "var(--dn-bd)" : "var(--up-bd)";
    return `<div class="fii-bar" style="height:${h}%;background:${bg};border:1px solid ${bd}"></div>`;
  }).join("");
  const color = SENTIMENT_COLOR[fii.sentiment] || "var(--dn)";
  return `<div class="tile">
    <div class="tile-eyebrow">FII flow context <div class="eyebrow-line"></div></div>
    <div class="tile-val" style="color:${color};font-size:24px">${escapeHtml(fii.value_label)}</div>
    <div class="fii-visual">${bars}</div>
    <div class="tile-label">${escapeHtml(fii.narrative)}</div>
  </div>`;
}

// ── Render full map into bento ────────────────────────────────────────────────

function renderMap(data) {
  const m = data.meta;
  document.getElementById("page-title").textContent = m.page_title;
  document.getElementById("page-sub").textContent = m.page_subtitle;
  document.getElementById("page-time").textContent = m.generated_at_ist;
  document.getElementById("live-badge-label").textContent = m.session_label;

  if (typeof m.selected_trigger_index === "number") {
    selectedTriggerIndex = m.selected_trigger_index;
    renderTriggerPicker();
  }
  if (m.selected_macro_driver && m.selected_macro_driver !== selectedMacroDriver) {
    selectedMacroDriver = m.selected_macro_driver;
    renderDriverPills();
  }

  const watchlist = data.watchlist_impacts || [];

  // Holdings + Watchlist side by side under one heading
  const holdingsRow = `
    ${sectionLabel("How this affects positions you own", "")}
    ${renderHoldings(data.holdings)}
    ${watchlist.length ? renderWatchlistImpacts(watchlist) : ""}
  `;

  // Stocks to watch + Key watch side by side
  const watchRow = `
    ${renderWatchStocks(data.watch_stocks)}
    ${renderKeyWatch(data.key_watch)}
  `;

  document.getElementById("bento").innerHTML = [
    renderTrigger(data.trigger),
    holdingsRow,
    watchRow,
    renderSignals(data.global_signals),
    renderCurrency(data.currency),
    sectionLabel("Event cascade", "How this ripples through the market"),
    renderCascade(data.cascade),
    sectionLabel("Sector impact", ""),
    renderSectors(data.sectors),
    `<div class="col5">${renderPortfolioSummary(data.portfolio_summary)}${renderFii(data.fii)}</div>`,
    `<div class="tile c12" style="background:var(--bg);display:flex;justify-content:space-between;padding:12px 18px">
      <div style="font-size:11px;font-family:var(--mono);color:var(--t4)">Data for informational purposes only · Not investment advice</div>
      <div style="font-size:11px;font-family:var(--mono);color:var(--t4)">Sources: ${escapeHtml(data.disclaimer_sources)}</div>
    </div>`,
  ].join("");

  // Scroll right panel back to top on new map load
  document.querySelector(".main-panel")?.scrollTo({ top: 0, behavior: "smooth" });
}

// ── Load macro map ────────────────────────────────────────────────────────────

async function loadMacroMap(triggerIndex = selectedTriggerIndex) {
  const token = ++mapLoadToken;

  setBentoLoading(
    `Building macro map for story #${triggerIndex + 1}…<br/><span style="color:var(--t4);font-size:10px">Market data → Claude analysis (~30–60s)</span>`
  );

  try {
    const res = await fetch(`/api/macro-map?trigger_index=${triggerIndex}&macro_driver=${selectedMacroDriver}`);
    if (!res.ok) throw new Error(await apiError(res));
    const data = await res.json();
    if (token !== mapLoadToken) return;
    renderMap(data);
  } catch (err) {
    if (token !== mapLoadToken) return;
    document.getElementById("bento").innerHTML = `
      <div class="empty-state">
        <div class="empty-icon">⚠️</div>
        <div class="empty-title">Failed to load macro map</div>
        <div class="empty-sub">${escapeHtml(err.message)}</div>
      </div>`;
  }
}

// ── Init ──────────────────────────────────────────────────────────────────────

async function init() {
  renderDriverPills();
  const ok = await loadTriggerCandidates();
  if (ok) await loadMacroMap(selectedTriggerIndex);
}

async function refreshAll() {
  const ok = await loadTriggerCandidates();
  if (ok) await loadMacroMap(selectedTriggerIndex);
}

document.getElementById("refresh-btn")?.addEventListener("click", refreshAll);
document.getElementById("reload-candidates-btn")?.addEventListener("click", () => {
  loadTriggerCandidates().then((ok) => { if (ok) loadMacroMap(selectedTriggerIndex); });
});

init();
