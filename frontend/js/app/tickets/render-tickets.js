"use strict";

/* The ticket list: tabs, filters, the table, and Previous / Next.
   Style: css/tickets.css (and css/responsive.css for the phone version, where each row becomes a card) */

/* Which columns each list shows. Only staff get the "action" column (the quick Resolve button). */
const COLUMNS = {
  waiting: ["order", "id", "issue", "priority", "wait", "action"],
  in_progress: ["id", "issue", "priority", "handler", "action"],
  resolved: ["id", "issue", "priority", "resolved"],
  search: ["id", "issue", "priority", "status"],
};

/* The width class of each column (set in css/tickets.css). */
const COLUMN_WIDTH_CLASS = {
  order: "order", id: "id", issue: "issue", priority: "priority", wait: "extra", handler: "extra",
  resolved: "extra", status: "extra", action: "action",
};

const HEADERS = {
  id: "ID", issue: "Issue", priority: "Priority", wait: "Waiting",
  handler: "Handled by", resolved: "Resolved", status: "Status", action: "",
};

function tableCell(column, t) {
  switch (column) {
    case "order": return `<td class="order">${t.queue_position}</td>`;
    case "id": return `<td class="id">${esc(t.id)}</td>`;
    case "issue": return `<td class="issue" title="${esc(t.issue)}"><span class="issue-text">${esc(t.issue)}</span>
      <span class="where">${esc(whereText(t))}</span></td>`;
    case "priority": return `<td class="priority">${tag(t)}</td>`;
    case "wait": return `<td class="extra">${waitPill(t.waited_minutes)}</td>`;
    case "handler": return `<td class="extra">${esc(t.handled_by || "Not assigned")}</td>`;
    case "resolved": return `<td class="extra">${formatTime(t.updated_at)}</td>`;
    case "action": return `<td class="action"><button type="button" class="row-action" data-action="resolve" data-id="${esc(t.id)}"
        aria-label="Mark ${esc(t.id)} as resolved">${iconSvg("check", 14)}<span>Resolve</span></button></td>`;
    default: {
      const text = t.status === "Waiting" ? `Waiting, number ${t.queue_position}` : t.status;
      return `<td class="extra">${esc(text)}</td>`;
    }
  }
}

function renderTabs() {
  $("#tabs").innerHTML = TABS.map((tab) => {
    const selected = !state.search && state.tab === tab.key;
    return `<button class="tab" role="tab" type="button" data-action="tab" data-tab="${tab.key}"
              aria-selected="${selected}">${tab.label}<span class="count">${state.summary[tab.key]}</span></button>`;
  }).join("");
  $("#list-tools").hidden = !isStaff();
}

/* All, Urgent, High, Normal, Low. The numbers are only known for the Waiting list. */
function renderChips() {
  const el = $("#chips");
  const hide = state.search !== null;
  el.hidden = hide;
  $("#building-filter").hidden = hide || !isStaff() || state.buildings.length === 0;
  if (hide) return;
  const counts = state.summary.waiting_by_priority;
  const chips = [{ value: null, label: "All", count: state.tab === "waiting" ? state.summary.waiting : null }]
    .concat([1, 2, 3, 4].map((p) => ({ value: p, label: PRIORITY_LABELS[p], count: state.tab === "waiting" ? counts[p] : null })));
  el.innerHTML = chips.map((c) => `
    <button type="button" class="chip" data-action="chip" data-priority="${c.value || ""}"
            aria-pressed="${state.priority === c.value}">
      ${c.value ? `<span class="legend-dot" data-p="${c.value}"></span>` : ""}${c.label}${c.count === null ? "" : ` <span class="chip-count">${c.count}</span>`}
    </button>`).join("");
}

/* The "All buildings" list. */
function renderBuildingFilter() {
  const select = $("#building-filter");
  const known = state.buildings.some((b) => b.name === state.building);
  if (state.building && !known) state.building = "";          // the building has no tickets any more
  select.innerHTML = `<option value="">All buildings</option>` + state.buildings
    .map((b) => `<option value="${esc(b.name)}" ${b.name === state.building ? "selected" : ""}>${esc(b.name)} (${b.count})</option>`).join("");
}

let lastListKey = null;          // which list was on screen (tab, filters, page, search)
let lastRowIds = new Set();      // the tickets that were in it

function renderList() {
  const searching = state.search !== null;
  const mode = searching ? "search" : state.tab;
  const columns = COLUMNS[mode].filter((c) => c !== "action" || isStaff());
  const items = searching ? state.search.items : state.list.items;
  const listKey = [mode, state.priority, state.building, state.page, searching ? state.search.query : ""].join("|");
  const sameList = listKey === lastListKey;
  const table = $("#ticket-table");
  table.className = columns.includes("order") ? "with-order" : "";

  renderSearchHeading(searching);

  if (items.length === 0) {
    $("#pager").innerHTML = "";
    table.innerHTML = `<tbody><tr class="empty-row"><td class="empty">${emptyMessage(searching)}</td></tr></tbody>`;
    lastListKey = listKey;
    lastRowIds = new Set();
    return;
  }

  const header = columns.map((c) => `<th>${c === "order" ? (isStaff() ? "Order" : "In line") : HEADERS[c]}</th>`).join("");
  const widths = columns.map((c) => `<col class="col-${COLUMN_WIDTH_CLASS[c]}">`).join("");
  const rows = items.map((t) => `
    <tr tabindex="0" data-id="${esc(t.id)}" aria-selected="${t.id === state.selectedId}">
      ${columns.map((c) => tableCell(c, t)).join("")}
    </tr>`).join("");
  table.innerHTML = `<colgroup>${widths}</colgroup><thead><tr>${header}</tr></thead><tbody>${rows}</tbody>`;

  // A different list (another tab, filter or page): the rows slide in. The same list again: only brand-new tickets glow.
  if (!sameList && lastListKey !== null) {
    table.classList.add("rows-enter");
    setTimeout(() => table.classList.remove("rows-enter"), 1400);
  } else if (sameList) {
    table.querySelectorAll("tbody tr[data-id]").forEach((row) => { if (!lastRowIds.has(row.dataset.id)) row.classList.add("row-new"); });
  }
  lastListKey = listKey;
  lastRowIds = new Set(items.map((x) => x.id));

  renderPager(searching);
}

function emptyMessage(searching) {
  if (searching) return `No tickets match “${esc(state.search.query)}”. Try a different ID or keyword.`;
  if (state.priority || state.building) return "No tickets match these filters.";
  if (state.tab === "waiting") return isStaff() ? "No tickets are waiting." : "You have no waiting tickets. Use New ticket to send one.";
  if (state.tab === "in_progress") return "Nothing is being worked on right now.";
  return "No tickets have been resolved yet.";
}

/* The tinted bar above the table while search results are showing. */
function renderSearchHeading(searching) {
  const heading = $("#list-heading");
  heading.hidden = !searching;
  if (!searching) return;
  const s = state.search;
  const extra = s.total > s.items.length ? ` Showing the newest ${s.items.length}.` : "";
  heading.innerHTML = `
    <span>${s.total} ${s.total === 1 ? "ticket matches" : "tickets match"} “${esc(s.query)}”.${extra}</span>
    <button class="btn" type="button" data-action="clear-search">Clear search</button>`;
}

function renderPager(searching) {
  const pager = $("#pager");
  if (searching || state.list.pages <= 1) { pager.innerHTML = ""; return; }
  const { page, pages, total } = state.list;
  const from = (page - 1) * PAGE_SIZE + 1;
  const to = Math.min(page * PAGE_SIZE, total);
  pager.innerHTML = `
    <span>Showing ${from} to ${to} of ${total}</span>
    <span class="pager-buttons">
      <button class="btn" type="button" data-action="page" data-target="tickets" data-delta="-1" ${page <= 1 ? "disabled" : ""}>Previous</button>
      <button class="btn" type="button" data-action="page" data-target="tickets" data-delta="1" ${page >= pages ? "disabled" : ""}>Next</button>
    </span>`;
}
