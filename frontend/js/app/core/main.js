"use strict";

/* Main: the last file. It wires everything together and starts the page. */

window.REDIRECT_ON_401 = true;     // if the login ends, go to the login page

/* Clicks: sidebar links, buttons with data-action, rows, and "select this ticket" buttons. */
function initClicks() {
  document.addEventListener("click", (event) => {
    if (!event.target.closest("#bell-wrap")) closeBell();       // a click anywhere outside the bell closes it
    const link = event.target.closest("[data-view]");
    if (link) { event.preventDefault(); goToView(link.dataset.view); return; }

    const button = event.target.closest("[data-action]");
    if (button) { handleAction(button); return; }

    const selector = event.target.closest("[data-select-id]");
    if (selector) { selectTicket(selector.dataset.selectId); return; }

    const row = event.target.closest("tr[data-id]");
    if (row) selectTicket(row.dataset.id);
  });
}

/* Drop-down lists. */
function initDropdowns() {
  document.addEventListener("change", (event) => {
    if (event.target.matches("[data-change]")) handleChange(event.target);
  });
  $("#audit-filter").addEventListener("change", (event) => {
    state.audit.category = event.target.value;
    state.audit.page = 1;
    refresh();
  });
  $("#building-filter").addEventListener("change", (event) => {
    state.building = event.target.value;
    state.page = 1;
    refresh();
  });
}

/* The note form is drawn again every few seconds, so it is caught here. Then the search box. (The dialog forms are in init-forms.js.) */
function initNoteAndSearchForms() {
  document.addEventListener("submit", (event) => {
    if (event.target.id !== "note-form") return;
    event.preventDefault();
    const text = $("#note-input").value.trim();
    if (text === "") { toast("Write a note first.", true); return; }
    addNote(text);
  });

  $("#search-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const query = $("#search-input").value.trim();
    if (query === "") { toast("Type a ticket ID or a keyword to search.", true); return; }
    runSearch(query);
  });
}

/* Recent activity: load older events when you reach the bottom. */
function initActivityScroll() {
  $("#activity-scroll").addEventListener("scroll", (event) => {
    const box = event.target;
    if (box.scrollTop + box.clientHeight >= box.scrollHeight - 40) loadMoreFeed();
  });
}

/* Keyboard: Enter opens a row, Escape closes the bell, "/" jumps to the search box, "n" starts a new ticket. */
function initKeyboard() {
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeBell();
    if (event.key === "Enter" && event.target.matches("tr[data-id]")) {
      selectTicket(event.target.dataset.id);
      return;
    }
    const typing = event.target.matches("input, textarea, select");
    if (typing || event.ctrlKey || event.metaKey || event.altKey) return;
    if (document.querySelector("dialog[open]") || state.view !== "dashboard") return;
    if (event.key === "/") { event.preventDefault(); $("#search-input").focus(); }
    if (event.key === "n") { event.preventDefault(); openTicketDialog(); }
  });
}

/* Live: every few seconds ask the server one tiny question, "did anything change?".
   If yes, reload at once. If no, do nothing (and once a minute reload anyway, so the waiting minutes stay right). */
function initLiveUpdates() {
  window.addEventListener("hashchange", applyAddress);
  setInterval(checkForChanges, PULSE_SECONDS * 1000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) checkForChanges(); });
}

function initEvents() {
  initClicks();
  initDropdowns();
  initNoteAndSearchForms();
  initActivityScroll();
  initKeyboard();
  initLiveUpdates();
}

let lastPulse = null;
let lastFullRefresh = Date.now();

async function checkForChanges() {
  if (document.hidden || document.querySelector("dialog[open]")) return;
  try {
    const { version } = await api("/api/pulse");
    const changed = lastPulse !== null && version !== lastPulse;
    lastPulse = version;
    if (changed || Date.now() - lastFullRefresh > FULL_REFRESH_SECONDS * 1000) {
      lastFullRefresh = Date.now();
      await refresh({ quiet: true });
    }
  } catch (error) { /* the next check tries again */ }
}

async function start() {
  try {
    state.me = (await api("/api/auth/me")).user;
  } catch (error) {
    return;     // api() already sent the browser to the login page
  }
  initForms();
  initEvents();
  state.view = viewFromAddress();
  document.body.classList.add("booting");                  // the sidebar and header slide in once
  setTimeout(() => document.body.classList.remove("booting"), 2000);
  await refresh();
  checkForChanges();
}

start();
