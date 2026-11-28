"use strict";

/* The Users page (administrator): the IT staff accounts, and the faculty roster.   Style: css/admin-pages.css */

function statusPill(status) {
  const kind = status === "Account created" || status === "Active" ? "pill-green"
    : status === "Disabled" ? "pill-red"
    : status === "Waiting for approval" ? "pill-amber" : "pill-neutral";
  return `<span class="pill ${kind}">${esc(status)}</span>`;
}

/* Set email, Reset password, and Disable or Enable. */
function accountButtons(person, isActive) {
  return `
    <button class="btn btn-small" type="button" data-action="set-email" data-key="${esc(person.key)}" data-name="${esc(person.full_name)}" data-email="${esc(person.email || "")}">Email</button>
    <button class="btn btn-small" type="button" data-action="reset-password" data-key="${esc(person.key)}" data-name="${esc(person.full_name)}">Reset password</button>
    <button class="btn btn-small ${isActive ? "btn-danger" : ""}" type="button" data-action="toggle-active" data-key="${esc(person.key)}"
      data-name="${esc(person.full_name)}" data-active="${isActive ? "false" : "true"}">${isActive ? "Disable" : "Enable"}</button>`;
}

function renderUsers() {
  document.querySelectorAll('[data-action="users-tab"]').forEach((button) => {
    button.setAttribute("aria-selected", String(button.dataset.tab === state.usersTab));
  });
  const badge = $("#roster-badge");                       // the number of requests that wait, like the one on the Users link
  badge.hidden = !(state.pending > 0);
  badge.textContent = state.pending > 99 ? "99+" : String(state.pending);
  badge.title = `${state.pending} waiting for approval`;
  const roster = state.usersTab === "roster";
  $("#roster-summary").hidden = !roster;
  if (roster) { renderRosterTable(); } else { renderStaffTable(); }
}

function renderStaffTable() {
  const rows = state.staff.map((u) => {
    const isMe = u.key === state.me.key;
    return `
      <tr>
        <td data-label="Name"><div class="person">${avatarHtml(u, "small")}
          <span><strong>${esc(u.full_name)}</strong><br><span class="muted small">@${esc(u.username)}</span></span></div></td>
        <td data-label="Role">${esc(u.role_label)}${isMe ? ' <span class="pill pill-green">You</span>' : ""}</td>
        <td data-label="Email" class="small">${emailCell(u.email)}</td>
        <td data-label="Status">${statusPill(u.is_active ? "Active" : "Disabled")}</td>
        <td data-label="Joined">${formatTime(u.created_at)}</td>
        <td data-label="" class="actions-cell">${isMe ? "" : accountButtons(u, u.is_active)}</td>
      </tr>`;
  }).join("");
  $("#users-table").innerHTML = `
    <thead><tr><th>Name</th><th>Role</th><th>Email</th><th>Status</th><th>Joined</th><th></th></tr></thead>
    <tbody>${rows}</tbody>`;
}

/* An email address, or a gentle reminder that the person cannot use Forgot password yet. */
function emailCell(email) {
  return email ? esc(email) : '<span class="muted">No email yet</span>';
}

/* The buttons at the end of a roster row: Approve or Reject a new request, the account buttons, or Edit and Remove. */
function rosterButtons(p) {
  if (p.is_pending) {
    return `<button class="btn btn-small btn-primary" type="button" data-action="approve-account" data-key="${esc(p.key)}" data-name="${esc(p.full_name)}">Approve</button>
           <button class="btn btn-small btn-danger" type="button" data-action="reject-account" data-key="${esc(p.key)}" data-name="${esc(p.full_name)}">Reject</button>`;
  }
  if (p.has_account) return accountButtons(p, p.status !== "Disabled");
  return `<button class="btn btn-small" type="button" data-action="edit-roster" data-key="${esc(p.key)}">Edit</button>
          <button class="btn btn-small btn-danger" type="button" data-action="remove-roster" data-id="${esc(p.employee_id)}">Remove</button>`;
}

function renderRosterTable() {
  const people = state.roster;
  const signedUp = people.filter((p) => p.has_account && !p.is_pending).length;
  const waiting = people.filter((p) => p.is_pending).length;
  const percent = people.length ? Math.round((signedUp / people.length) * 100) : 0;
  $("#roster-summary").innerHTML = people.length === 0
    ? `<div><strong>The roster is empty.</strong>
       <div class="muted small">Add faculty one by one, import a CSV file, or press "Load CMDI list". Then they can ask for an account with their employee ID.</div></div>`
    : `<div class="roster-text"><strong>${signedUp} of ${people.length} faculty ${signedUp === 1 ? "has" : "have"} an account.${waiting ? ` <span class="waiting-count">${waiting} waiting for your approval.</span>` : ""}</strong>
       <div class="muted small">People ask for an account on the Create account page with their employee ID. You approve each request here, and they get an email.</div></div>
       <div class="progress" role="progressbar" aria-valuenow="${percent}" aria-valuemin="0" aria-valuemax="100"><span style="width: ${percent}%"></span></div>`;

  if (people.length === 0) {
    $("#users-table").innerHTML = `<tbody><tr class="empty-row"><td class="empty">No faculty in the roster yet.</td></tr></tbody>`;
    return;
  }
  const ordered = [...people].sort((a, b) => Number(b.is_pending) - Number(a.is_pending));      // the requests that wait come first
  const rows = ordered.map((p) => `
    <tr${p.is_pending ? ' class="row-waiting"' : ""}>
      <td data-label="Name"><div class="person">${avatarHtml(p, "small")}
        <span><strong>${esc(p.full_name)}</strong><br><span class="muted small">${esc(p.employee_id)}</span></span></div></td>
      <td data-label="Office">${esc(p.building || "-")}${p.position ? `<br><span class="muted small">${esc(p.position)}</span>` : ""}</td>
      <td data-label="Email" class="small">${emailCell(p.email)}</td>
      <td data-label="Account">${statusPill(p.status)}</td>
      <td data-label="" class="actions-cell">${rosterButtons(p)}</td>
    </tr>`).join("");
  $("#users-table").innerHTML = `
    <thead><tr><th>Name and employee ID</th><th>Office</th><th>Email</th><th>Account</th><th></th></tr></thead>
    <tbody>${rows}</tbody>`;
}
