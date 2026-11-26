"use strict";

/* The Tools page (administrator): sample data, building list, how the data structures look right now, speed test.   Style: css/admin-pages.css */

function renderTools() {
  renderInside();
  renderBench();
  const count = state.inside ? state.inside.sample_count : 0;
  const button = $("#remove-samples-btn");
  button.disabled = count === 0;
  button.textContent = count ? `Delete sample tickets (${count.toLocaleString()})` : "Delete sample tickets";
  button.title = count ? "Deletes only the loaded sample tickets" : "There are no sample tickets";
  renderBuildingInfo();
  renderMailInfo();
}

/* Tools > Building list: what is in buildings.txt now, and where the file is. */
/* Tools > Email: is Gmail ready, and if not, what is missing. */
function renderMailInfo() {
  const mail = state.mail;
  $("#mail-info").innerHTML = mail
    ? `<p class="mail-status ${mail.ready ? "ok" : "bad"}"><span class="mail-dot"></span>${esc(mail.message)}</p>`
    : "";
}

function renderBuildingInfo() {
  const file = state.inside && state.inside.buildings_file;
  $("#building-info").innerHTML = `
    ${state.presets.length ? `<div class="building-chips">${state.presets.map((b) => `<span class="pill pill-neutral">${esc(b)}</span>`).join("")}</div>`
      : `<p class="muted small">The list is empty. Add buildings to buildings.txt.</p>`}
    ${file ? `<p class="muted small file-path">File: <code>${esc(file)}</code></p>` : ""}`;
}

/* A look at the heap and the hash table, so the data structures can be explained during the defense. */
function renderInside() {
  const info = state.inside;
  const el = $("#inside");
  if (!info) { el.innerHTML = ""; return; }
  const cells = info.heap_preview.map((c) => `
    <li class="heap-cell" data-p="${c.priority}" title="Position ${c.index} in the heap list">
      <span class="idx">${c.index}</span><span class="mono">${esc(c.id)}</span><span>${esc(c.label)}</span>
    </li>`).join("");
  const t = info.table;
  el.innerHTML = `
    <div>
      <h3>Heap list (first ${info.heap_preview.length} of ${info.heap_size}). Position 0 is served next.</h3>
      ${cells ? `<ol class="heap-cells">${cells}</ol>` : `<p class="muted">The heap is empty.</p>`}
    </div>
    <div>
      <h3>Hash table</h3>
      <div class="stat-row">
        <span>Tickets stored <strong>${t.stored}</strong></span>
        <span>Buckets <strong>${t.buckets}</strong></span>
        <span>Load factor <strong>${t.load}</strong></span>
        <span>Longest chain <strong>${t.longest_chain}</strong></span>
        <span>Undo steps <strong>${info.undo_depth}</strong></span>
        <span>Redo steps <strong>${info.redo_depth}</strong></span>
        <span>Sample tickets <strong>${info.sample_count.toLocaleString()}</strong></span>
      </div>
    </div>`;
}

function renderBench() {
  const el = $("#bench");
  if (state.bench === "running") { el.innerHTML = `<p class="muted">Running the test…</p>`; return; }
  if (!state.bench) { el.innerHTML = ""; return; }
  const rows = state.bench.map((r) => `
    <tr>
      <td>${r.tickets.toLocaleString()}</td><td>${r.heap_insert_ms}</td><td>${r.heap_extract_ms}</td>
      <td>${r.table_put_ms}</td><td>${r.table_lookup_ms}</td><td>${r.list_scan_ms}</td>
    </tr>`).join("");
  const lookups = state.bench[0].lookups.toLocaleString();
  el.innerHTML = `
    <div class="bench-scroll"><table class="bench-table">
      <thead><tr><th>Tickets</th><th>Heap: add all</th><th>Heap: serve all</th>
        <th>Hash table: add all</th><th>Hash table: ${lookups} lookups</th><th>Plain list: ${lookups} lookups</th></tr></thead>
      <tbody>${rows}</tbody>
    </table></div>
    <p class="note">All times are in milliseconds on this computer. The hash table lookups stay nearly flat as the tickets grow, while scanning a plain list takes longer the more tickets there are.</p>`;
}
