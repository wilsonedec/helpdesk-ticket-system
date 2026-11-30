"use strict";

/* Actions (core): loading the data, the "ask, do, then tell" helper, and the routing of clicks.
   The actions themselves are in actions-tickets.js and actions-admin.js. */

/* ------------------------------------------------------------------ loading */

function listUrl() {
  const priority = state.priority ? `&priority=${state.priority}` : "";
  const building = state.building ? `&building=${encodeURIComponent(state.building)}` : "";
  return `/api/tickets?status=${state.tab}&page=${state.page}${priority}${building}`;
}

/* Fetch everything the current view needs, then draw it. */
let lastSignature = "";

/* The requests the current page needs, by name. Each one is started at once, so the page waits only for the slowest. */
function requestsForView() {
  const jobs = { summary: api("/api/summary") };
  if (isAdmin()) jobs.pending = api("/api/admin/pending-count");       // the number on the Users link
  if (state.view === "dashboard") {
    if (state.search) jobs.found = api(`/api/search?q=${encodeURIComponent(state.search.query)}`);
    else jobs.list = api(listUrl());
    if (state.selectedId) jobs.detail = api(`/api/tickets/${encodeURIComponent(state.selectedId)}`).catch(() => null);
    if (isStaff()) {
      jobs.feed = api("/api/activity?limit=20");
      jobs.hourly = api("/api/hourly");
      jobs.buildings = api("/api/buildings");
    }
  } else if (state.view === "users") {
    if (state.usersTab === "accounts") jobs.staff = api("/api/admin/staff");
    else jobs.roster = api("/api/admin/roster");
  } else if (state.view === "audit") {
    jobs.audit = api(`/api/admin/audit?page=${state.audit.page}&category=${state.audit.category}`);
  } else if (state.view === "tools") {
    jobs.inside = api("/api/admin/inside");
    jobs.presets = api("/api/building-presets");
    jobs.mail = api("/api/admin/mail");
  }
  return jobs;
}

/* Copy the answers into the state, so render() can draw them. */
function applyData(data) {
  state.summary = data.summary;
  if (data.pending) state.pending = data.pending.count;
  if (data.list) { state.list = data.list; state.page = data.list.page; }
  if (data.found) state.search = data.found;
  if ("detail" in data) {
    state.detail = data.detail;
    if (!data.detail) state.selectedId = null;
  }
  if (!state.selectedId) state.detail = null;
  if (data.feed) mergeFeed(data.feed);
  if (data.hourly) state.hourly = data.hourly;
  if (data.buildings) state.buildings = data.buildings;
  if (data.staff) state.staff = data.staff;
  if (data.roster) state.roster = data.roster;
  if (data.audit) state.audit = { ...data.audit, category: state.audit.category };
  if (data.inside) state.inside = data.inside;
  if (data.presets) state.presets = data.presets.buildings;
  if (data.mail) state.mail = data.mail;
}

/* Ask the server for what the page needs, and draw it. With quiet = true (the automatic reload), nothing is drawn if nothing changed. */
async function refresh({ quiet = false } = {}) {
  try {
    const jobs = requestsForView();
    const names = Object.keys(jobs);
    const results = await Promise.all(Object.values(jobs));
    const data = Object.fromEntries(names.map((name, i) => [name, results[i]]));

    // The page reloads by itself every few seconds. If nothing changed, leave the screen alone (no flicker).
    const signature = JSON.stringify([state.view, state.tab, state.page, state.priority, state.building, state.selectedId,
      state.usersTab, state.audit.category, state.search && state.search.query, data]);
    if (quiet && signature === lastSignature) { loadNotifications(); return; }
    lastSignature = signature;

    applyData(data);
    render();
    loadNotifications();
  } catch (error) {
    toast(error.message, true);
  }
}

/* Put the newest events on top of the Recent activity box, and keep the older ones the person already scrolled to. */
function mergeFeed(fresh) {
  const feed = state.feed;
  if (fresh.items.length === 0) {
    state.feed = { items: [], hasMore: false, loading: false };
  } else if (feed.items.length === 0 || fresh.items[0].id < feed.items[0].id) {
    state.feed = { items: fresh.items, hasMore: fresh.has_more, loading: false };
  } else {
    const newest = feed.items[0].id;
    feed.items = fresh.items.filter((e) => e.id > newest).concat(feed.items);
  }
}

/* Called when the Recent activity box is scrolled to the bottom: load the next older events. */
async function loadMoreFeed() {
  const feed = state.feed;
  if (feed.loading || !feed.hasMore || feed.items.length === 0) return;
  feed.loading = true;
  renderActivity();
  try {
    const older = await api(`/api/activity?limit=20&before_id=${feed.items[feed.items.length - 1].id}`);
    feed.items = feed.items.concat(older.items);
    feed.hasMore = older.has_more;
  } catch (error) {
    toast(error.message, true);
  }
  feed.loading = false;
  renderActivity();
}

/* ------------------------------------------------------- ask, do, then tell */

/* Do something that changes data:
     1. ask "are you sure?" (if `confirm` is given)
     2. do it, and update the screen
     3. tell the person it is done with an alert dialog (if `success` is given)
   If the person says no, nothing happens. */
async function perform(action, { button, confirm, success } = {}) {
  if (confirm) {
    const sure = await confirmAction(confirm);
    if (!sure) { await refresh(); return null; }        // refresh puts any drop-down list back the way it was
  }
  if (button) button.disabled = true;
  try {
    const result = await action();
    await refresh();
    if (success) {
      const info = success(result);
      if (info) showAlert(info);
    }
    return result === undefined ? true : result;
  } catch (error) {
    toast(error.message, true);
    await refresh();
    return null;
  } finally {
    if (button) button.disabled = false;
  }
}

async function logOut() {
  const sure = await confirmAction({
    title: "Log out?",
    message: "Are you sure you want to log out? You will need to log in again.",
    confirmLabel: "Yes, log out",
  });
  if (!sure) return;
  showScreenOverlay("Signing you out…", "See you again soon.");
  try { await post("/api/auth/logout"); } catch (error) { /* already logged out */ }
  await wait(900);                                       // long enough to see the goodbye
  window.location.href = "/login?out=1";
}

/* ------------------------------------------------------ routing of clicks */

/* Small actions that only move around the lists. */
function selectTab(button) {
  state.search = null;
  state.tab = button.dataset.tab;
  state.page = 1;
  state.priority = null;
  return refresh();
}

function selectPriorityChip(button) {
  state.priority = Number(button.dataset.priority) || null;
  state.page = 1;
  return refresh();
}

function turnPage(button) {
  const target = button.dataset.target === "audit" ? state.audit : state;
  target.page += Number(button.dataset.delta);
  return refresh();
}

function clearSearch() {
  state.search = null;
  $("#search-input").value = "";
  return refresh();
}

/* Every button carries a data-action value. This table says what each name does, grouped by the part of the page it belongs to.
   To add a button: write its function, and add one line here. */
const ACTIONS = {
  // tickets
  "process": (button) => processNext(button),
  "resolve": (button) => resolveTicket(button, button.dataset.id),
  "reopen": (button) => reopenTicket(button, button.dataset.id),
  "assign": (button) => assignTicket(button, button.dataset.id),
  "undo": (button) => undoLast(button),
  "redo": (button) => redoLast(button),
  "tab": selectTab,
  "chip": selectPriorityChip,
  "page": turnPage,
  "clear-search": clearSearch,
  "export-tickets": (button) => exportTickets(button.dataset.format),
  "choose-picture": (button) => chooseExistingPicture(button.dataset.id),
  "remove-picture": (button) => removePicture(button, button.dataset.id),
  "new-ticket": () => openTicketDialog(),
  "choose-ticket-picture": () => chooseNewTicketPicture(),
  // notifications
  "toggle-bell": () => toggleBell(),
  "open-notification": (button) => openNotification(button.dataset.id, button.dataset.time),
  // administrator: users and the roster
  "users-tab": (button) => switchUsersTab(button.dataset.tab),
  "add-staff": () => openStaffDialog(),
  "add-faculty": () => openFacultyDialog(),
  "import-roster": () => openImportDialog(),
  "load-cmdi": (button) => loadCmdiList(button),
  "edit-roster": (button) => openFacultyDialog(state.roster.find((p) => p.key === button.dataset.key)),
  "remove-roster": (button) => removeFromRoster(button),
  "approve-account": (button) => approveAccount(button),
  "reject-account": (button) => rejectAccount(button),
  "set-email": (button) => openEmailDialog(button.dataset.key, button.dataset.name, button.dataset.email),
  "toggle-active": (button) => toggleActive(button),
  "reset-password": (button) => openResetDialog(button),
  "choose-csv": () => $("#csv-input").click(),
  // administrator: tools, email and audit trail
  "mail-test": (button) => sendTestEmail(button),
  "seed": (button) => loadSamples(button),
  "remove-samples": (button) => removeSamples(button),
  "bench": (button) => runBenchmark(button),
  "cleanup": (button) => cleanUp(button),
  "reset": (button) => resetTickets(button),
  "export-audit": (button) => exportAudit(button.dataset.format),
  // my account
  "edit-name": () => openNameDialog(),
  "change-password": () => openPasswordDialog(),
  "change-photo": () => openPhotoDialog(),
  "choose-photo": () => chooseMyPhoto(),
  "remove-photo": (button) => removeMyPhoto(button),
  "logout": () => logOut(),
  "close-dialog": (button) => button.closest("dialog").close(),
};

function handleAction(button) {
  const run = ACTIONS[button.dataset.action];
  return run ? run(button) : null;
}

/* Drop-down lists that act as soon as the choice changes: data-change="name". */
const CHANGES = {
  "priority": (select) => changePriority(select),
};

function handleChange(select) {
  const run = CHANGES[select.dataset.change];
  return run ? run(select) : null;
}
