"use strict";

/* The Audit trail page (administrator): who did what, with filters and pages.   Style: css/admin-pages.css */

function renderAudit() {
  const a = state.audit;
  const rows = a.items.map((e) => `
    <tr>
      <td data-label="Time">${formatTime(e.time)}</td>
      <td data-label="User">${esc(e.username)}</td>
      <td data-label="Type"><span class="pill ${e.category === "account" ? "pill-amber" : "pill-neutral"}">${e.category === "account" ? "Account" : "Ticket"}</span></td>
      <td data-label="Action"><strong>${esc(e.action)}</strong></td>
      <td data-label="Details">${esc(e.details)}</td>
    </tr>`).join("");
  $("#audit-table").innerHTML = a.items.length === 0
    ? `<tbody><tr class="empty-row"><td class="empty">No events yet.</td></tr></tbody>`
    : `<thead><tr><th>Time</th><th>User</th><th>Type</th><th>Action</th><th>Details</th></tr></thead><tbody>${rows}</tbody>`;
  $("#audit-pager").innerHTML = a.pages <= 1 ? "" : `
    <span>Page ${a.page} of ${a.pages} (${a.total} events)</span>
    <span class="pager-buttons">
      <button class="btn" type="button" data-action="page" data-target="audit" data-delta="-1" ${a.page <= 1 ? "disabled" : ""}>Previous</button>
      <button class="btn" type="button" data-action="page" data-target="audit" data-delta="1" ${a.page >= a.pages ? "disabled" : ""}>Next</button>
    </span>`;
}
