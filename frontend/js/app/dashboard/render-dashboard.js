"use strict";

/* The top of the dashboard: number cards, the "Next in line" banner, the priority donut,
   the hour chart, and the "Waiting the longest" list.   Style: css/dashboard.css */

function renderKpis() {
  const s = state.summary;
  const staff = isStaff();
  const cards = staff ? [
    { label: "Waiting", value: s.waiting, tint: "blue", icon: "clock",
      note: s.oldest_wait_minutes === null ? "Nothing is waiting" : `Oldest waited ${formatWait(s.oldest_wait_minutes)}` },
    { label: "In progress", value: s.in_progress, tint: "amber", icon: "play", note: "Being handled now" },
    { label: "Resolved", value: s.resolved, tint: "green", icon: "check", note: "All time" },
    { label: "Urgent waiting", value: s.waiting_by_priority["1"], tint: "red", icon: "alert", note: "Always served first" },
  ] : [
    { label: "Waiting", value: s.waiting, tint: "blue", icon: "clock", note: "In line for the IT staff" },
    { label: "In progress", value: s.in_progress, tint: "amber", icon: "play", note: "The IT staff are on it" },
    { label: "Resolved", value: s.resolved, tint: "green", icon: "check", note: "Done" },
    { label: "All my tickets", value: s.total, tint: "navy", icon: "list", note: "Everything you sent" },
  ];
  $("#kpis").innerHTML = cards.map((c, i) => `
    <div class="kpi tint-${c.tint}" style="--i: ${i}">
      <div class="kpi-top"><span>${c.label}</span><span class="kpi-icon ${c.tint}">${iconSvg(c.icon, 20)}</span></div>
      <div class="kpi-value" data-label="${esc(c.label)}" data-value="${c.value}">${c.value}</div>
      <div class="kpi-note">${c.note}</div>
    </div>`).join("");

  // The numbers count up (or down) from the last value, so a change is easy to notice.
  document.querySelectorAll("#kpis .kpi-value").forEach((el) => {
    const to = Number(el.dataset.value);
    const from = kpiBefore.has(el.dataset.label) ? kpiBefore.get(el.dataset.label) : 0;
    const known = kpiBefore.has(el.dataset.label);
    kpiBefore.set(el.dataset.label, to);
    countNumber(el, from, to);
    if (known && from !== to) el.closest(".kpi").classList.add("kpi-bump");      // a small pulse tells you it changed
  });
}

const kpiBefore = new Map();

function countNumber(el, from, to, duration = 900) {
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (from === to || calm) { el.textContent = to.toLocaleString(); return; }
  const started = performance.now();
  const step = (now) => {
    const t = Math.min(1, (now - started) / duration);
    const eased = 1 - Math.pow(1 - t, 3);                          // starts fast, slows down at the end
    el.textContent = Math.round(from + (to - from) * eased).toLocaleString();
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function renderBanner() {
  const el = $("#next-up");
  const ticket = state.summary.next_up;
  if (!ticket) {
    el.removeAttribute("data-p");
    el.innerHTML = `
      <div class="banner-clear">
        <svg class="clear-art" viewBox="0 0 96 96" aria-hidden="true">
          <circle class="ring ring-1" cx="48" cy="48" r="44"/><circle class="ring ring-2" cx="48" cy="48" r="32"/>
          <circle class="clear-disc" cx="48" cy="48" r="22"/><path class="clear-check" d="M37 49l8 8 15-17"/>
        </svg>
        <div class="banner-empty">All clear. No tickets are waiting.
          <span>New tickets will appear here the moment they are sent.</span>
        </div>
      </div>`;
    return;
  }
  el.dataset.p = ticket.priority;
  el.innerHTML = `
    <div class="banner-body">
      <div class="banner-main">
        <p class="banner-label">Next in line</p>
        <h2 class="banner-title"><span class="mono">${esc(ticket.id)}</span>${esc(ticket.issue)}</h2>
        <div class="banner-meta">
          ${tag(ticket)}
          <span>${iconSvg("pin", 14)} ${esc(whereText(ticket))}</span>
          <span>Reported by ${esc(ticket.reporter)}</span>
          <span class="pill pill-on-navy">Waiting ${formatWait(ticket.waited_minutes)}</span>
        </div>
      </div>
      <div class="banner-action">
        <button class="btn-mint" type="button" data-action="process">Process next ticket</button>
        <span class="banner-count">${state.summary.waiting} waiting</span>
      </div>
    </div>`;
}

/* The donut: one colored arc for each priority. */
function renderPriorityCard() {
  const counts = state.summary.waiting_by_priority;
  const total = state.summary.waiting;
  const radius = 40;
  const circumference = 2 * Math.PI * radius;
  let used = 0;
  const arcs = [1, 2, 3, 4].filter((p) => counts[p] > 0).map((p) => {
    const length = (counts[p] / total) * circumference;
    const arc = `<circle class="donut-arc" cx="50" cy="50" r="${radius}" fill="none" stroke-width="14" transform="rotate(-90 50 50)"
      style="stroke: var(--p${p})" stroke-dasharray="${length} ${circumference - length}" stroke-dashoffset="${-used}"/>`;
    used += length;
    return arc;
  }).join("");
  const legend = [1, 2, 3, 4].map((p) => `
    <div class="legend-row"><span class="legend-dot" data-p="${p}"></span>
      <strong>${counts[p]}</strong><span class="muted">${PRIORITY_LABELS[p]}</span></div>`).join("");
  $("#priority-card").innerHTML = `
    <svg class="donut" width="132" height="132" viewBox="0 0 100 100" role="img"
         aria-label="Waiting tickets by priority">
      <circle cx="50" cy="50" r="${radius}" fill="none" stroke-width="14" style="stroke: var(--bar-empty)"/>
      ${arcs}
      <text x="50" y="55" text-anchor="middle" font-size="20" font-weight="600" fill="currentColor">${total}</text>
    </svg>
    <div class="legend"><h2 class="card-title">Waiting by priority</h2>${legend}</div>`;
}

/* Bars: how many tickets arrived in each hour of today. */
function renderHourlyCard() {
  const data = state.hourly;
  if (!data) { $("#hourly-card").innerHTML = ""; return; }
  const most = Math.max(1, ...data.hours.map((h) => h.count));
  const bars = data.hours.map((h, index) => {
    const height = h.count ? Math.max(8, Math.round((h.count / most) * 120)) : 4;
    const kind = h.count === 0 ? "empty" : h.label === data.busiest ? "peak" : "";
    return `
      <div class="chart-col" style="--i: ${index}" title="${h.label}: ${h.count} ${h.count === 1 ? "ticket" : "tickets"}">
        <span class="chart-n">${h.count || ""}</span>
        <div class="chart-bar ${kind}" style="height: ${height}px"></div>
        <span class="chart-label">${h.label}</span>
      </div>`;
  }).join("");
  $("#hourly-card").innerHTML = `
    <div class="card-head">
      <h2 class="card-title">Tickets today by hour</h2>
      <span class="muted small">${data.busiest ? `Busiest hour: ${data.busiest}` : "No tickets sent today yet"}</span>
    </div>
    <div class="chart">${bars}</div>`;
}

function renderLongestCard() {
  const items = state.summary.longest_waiting;
  const rows = items.map((t) => `
    <button type="button" class="longest-row" data-select-id="${esc(t.id)}">
      <span class="longest-text"><span class="mono small">${esc(t.id)}</span><span class="longest-issue">${esc(t.issue)}</span>
        <span class="longest-where muted small">${esc(whereText(t))}</span></span>
      ${waitPill(t.waited_minutes)}
    </button>`).join("");
  $("#longest-card").innerHTML = `
    <h2 class="card-title">Waiting the longest</h2>
    ${rows || '<p class="muted">Nothing is waiting.</p>'}`;
}
