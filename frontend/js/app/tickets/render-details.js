"use strict";

/* The side cards: ticket details (with the action buttons, the picture and the notes), recent activity,
   and the Undo button.   Style: css/tickets.css */

function priorityOptions(selected) {
  return [1, 2, 3, 4].map((p) =>
    `<option value="${p}" ${p === selected ? "selected" : ""}>${PRIORITY_LABELS[p]}</option>`).join("");
}

/* The buttons for the selected ticket. They sit near the top so they are easy to reach. Only staff see them. */
function detailActions(t) {
  if (!isStaff()) return "";
  if (t.status === "Resolved") {
    return `<div class="detail-actions"><button class="btn btn-block" type="button" data-action="reopen" data-id="${esc(t.id)}">Reopen ticket</button></div>`;
  }
  const priority = t.status === "Waiting" ? `
    <select id="detail-priority" class="select" data-change="priority" data-id="${esc(t.id)}" aria-label="Priority">${priorityOptions(t.priority)}</select>` : "";
  return `<div class="detail-actions">
    <button class="btn btn-primary detail-main" type="button" data-action="resolve" data-id="${esc(t.id)}">Mark as resolved</button>
    <button class="btn" type="button" data-action="assign" data-id="${esc(t.id)}">${takesOver(t) ? "Take over" : "Assign to me"}</button>
    ${priority}</div>`;
}

/* True when somebody else is handling the ticket. Then the button is "Take over", and it is recorded as a handover. */
function takesOver(t) {
  return Boolean(t.handled_by) && t.handled_by !== state.me.full_name;
}

/* The latest handover in the history: who gave the ticket up, and who took it. */
function lastHandover(t) {
  const event = (t.history || []).find((e) => e.action === "Handed over ticket");
  const match = event && /handed over from (.+) to (.+)$/.exec(event.details);
  return match ? { from: match[1], to: match[2], time: event.time } : null;
}

/* What happened to the ticket, newest first. A handover has its own icon and color, so it is easy to spot. */
function historySection(t) {
  if (!isStaff() || !t.history) return "";
  const rows = t.history.map((e) => {
    const handover = e.action === "Handed over ticket";
    const detail = handover || e.action === "Added note" ? e.details.replace(/^T-\d+( \([^)]*\))?: /, "") : "";
    return `<li class="${handover ? "is-handover" : ""}">
      <span class="history-dot">${handover ? iconSvg("handover", 13) : ""}</span>
      <div><strong>${esc(e.action)}</strong>${detail ? `<span>${esc(detail)}</span>` : ""}
        <span class="note-meta">${esc(e.username)}, ${formatTime(e.time)}</span></div></li>`;
  }).join("");
  return `<section class="detail-section"><div class="section-head"><strong>History</strong><span class="muted small">Who did what</span></div>
    ${rows ? `<ol class="history">${rows}</ol>` : '<p class="muted small">Nothing yet.</p>'}</section>`;
}

function pictureSection(t) {
  const url = ticketPictureUrl(t);
  const buttons = `
    <button class="btn btn-small" type="button" data-action="choose-picture" data-id="${esc(t.id)}">${t.has_picture ? "Replace" : "Add picture"}</button>
    ${t.has_picture ? `<button class="btn btn-small btn-danger" type="button" data-action="remove-picture" data-id="${esc(t.id)}">Remove</button>` : ""}`;
  const body = t.has_picture
    ? `<a class="picture-frame" href="${url}" target="_blank" rel="noopener" title="Open the full picture">
         <img src="${url}" alt="Picture of the problem, sent with ${esc(t.id)}"></a>`
    : `<p class="muted small">No picture yet. A picture of the problem helps the IT staff.</p>`;
  return `<section class="detail-section"><div class="section-head"><strong>Picture</strong><span class="section-actions">${buttons}</span></div>${body}</section>`;
}

function notesSection(t) {
  if (!isStaff()) return "";
  const notes = (t.notes || []).map((n) => `
    <li>${avatarHtml({ full_name: n.author }, "small")}
      <div><span>${esc(n.text)}</span><span class="note-meta">${esc(n.author)}, ${formatTime(n.created_at)}</span></div></li>`).join("");
  return `<section class="detail-section"><div class="section-head"><strong>Notes</strong><span class="muted small">Only the IT staff see these</span></div>
    ${notes ? `<ul class="notes">${notes}</ul>` : '<p class="muted small">No notes yet.</p>'}
    <form id="note-form" class="note-form">
      <input id="note-input" type="text" maxlength="300" placeholder="Add a note" aria-label="Add a note" autocomplete="off">
      <button class="btn btn-small" type="submit">Add</button>
    </form></section>`;
}

function renderDetail() {
  const el = $("#detail");
  const t = state.detail;

  // The page reloads every few seconds. Keep a note that is half typed.
  const noteField = $("#note-input");
  const draft = noteField ? noteField.value : "";
  const hadFocus = Boolean(noteField) && document.activeElement === noteField;

  if (!t) {
    el.innerHTML = `<h2 class="card-title">Ticket details</h2>
      <p class="muted">Select a ticket from the list, or search by ID, to see its details here.</p>`;
    return;
  }
  const status = t.status === "Waiting" ? `Waiting, number ${t.queue_position} in line`
    : t.status === "In progress" ? `In progress${t.handled_by ? `, ${esc(t.handled_by)} is on it` : ""}` : "Resolved";
  el.innerHTML = `
    <div class="detail-head"><h2>${esc(t.id)}</h2>${tag(t)}</div>
    <p class="detail-issue">${esc(t.issue)}</p>
    <p class="detail-where">${iconSvg("pin", 15)} ${esc(whereText(t) || "No location")}</p>
    ${detailActions(t)}
    <dl class="facts">
      <dt>Status</dt><dd>${status}</dd>
      <dt>Reported by</dt><dd>${esc(t.reporter)}</dd>
      <dt>Submitted</dt><dd>${formatTime(t.created_at)}</dd>
      ${t.status === "Waiting" ? `<dt>Waiting</dt><dd>${waitPill(t.waited_minutes)}</dd>` : ""}
      ${t.handled_by ? `<dt>Handled by</dt><dd>${esc(t.handled_by)}${lastHandover(t) ? `<span class="handover-badge" title="Handed over from ${esc(lastHandover(t).from)}">${iconSvg("handover", 12)} Handed over from ${esc(lastHandover(t).from)}</span>` : ""}</dd>` : ""}
      <dt>Last update</dt><dd>${formatTime(t.updated_at)}</dd>
    </dl>
    ${pictureSection(t)}
    ${notesSection(t)}
    ${historySection(t)}`;

  const field = $("#note-input");
  if (field && draft) { field.value = draft; if (hadFocus) field.focus(); }
}

/* The Recent activity box. It scrolls, and loads older events when you reach the bottom. */
function renderActivity() {
  const card = $("#activity-card");
  card.hidden = !isStaff();
  if (!isStaff()) return;
  const feed = state.feed;
  $("#activity").innerHTML = feed.items.length === 0
    ? `<li class="muted">Nothing has happened yet.</li>`
    : feed.items.map((e) => `
      <li><time>${formatTime(e.time)}</time>
        <span class="text"><strong>${esc(e.action)}</strong> ${esc(e.details)}<span class="by">by ${esc(e.username)}</span></span>
      </li>`).join("");
  $("#activity-end").textContent = feed.loading ? "Loading more…"
    : feed.items.length && !feed.hasMore ? "That is everything from the start." : "";
}

/* Undo and Redo sit side by side. Each one is only on when it has something to do. */
function renderUndo() {
  const s = state.summary;
  const undo = $("#undo-btn");
  const canUndo = Boolean(s && s.can_undo);
  undo.disabled = !canUndo;
  undo.title = canUndo ? `Undo: ${s.undo_label}` : "Nothing to undo";
  const redo = $("#redo-btn");
  const canRedo = Boolean(s && s.can_redo);
  redo.disabled = !canRedo;
  redo.title = canRedo ? `Redo: ${s.redo_label}` : "Nothing to redo";
}
