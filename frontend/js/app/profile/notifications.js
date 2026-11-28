"use strict";

/* The bell in the page header, like the one on Facebook.
   - It keeps the newest 15 notifications. When a 16th arrives, only the oldest one drops off.
   - The red number counts the ones you have not seen. The moment you click the bell, everything in it counts as read
     and the red number disappears. You do not have to click each notification.
   - While the bell is open, the notifications that were new stay in bold, so you can see what you missed.
     When you close the bell, they turn dim like the rest.
   - Click a notification and it opens its ticket. It is never deleted: it stays in the list as a record.
   - Staff are told about new tickets sent by others. Faculty are told when their own tickets change.
   The browser remembers which ones you saw.   Style: css/app-layout.css and css/animations.css */

const bell = { items: [], open: false, ringing: false, fresh: new Set() };       // `fresh`: the ones that were new when the bell was opened

const NOTIFICATION_LIMIT = 15;                    // the same number as NOTIFICATION_LIMIT in backend/settings.py
const notificationKey = (n) => `${n.ticket_id}|${n.time}`;
const unreadCount = () => bell.items.filter((n) => !n.read).length;

function openedStorageKey() {
  return `helpdesk-notifications-opened:${state.me.key}`;
}

/* The notifications this person already opened. null means this browser never saw the bell before. */
function openedKeys() {
  try {
    const saved = localStorage.getItem(openedStorageKey());
    return saved === null ? null : new Set(JSON.parse(saved));
  } catch (error) { return new Set(); }
}

function saveOpenedKeys(keys) {
  try { localStorage.setItem(openedStorageKey(), JSON.stringify([...keys].slice(-60))); } catch (error) { /* not remembered */ }
}

async function loadNotifications() {
  try {
    const { items } = await api("/api/notifications");
    let opened = openedKeys();
    if (opened === null) {                       // the first time in this browser: what is already there counts as seen
      opened = new Set(items.map(notificationKey));
      saveOpenedKeys(opened);
    }
    const before = unreadCount();
    bell.items = items.map((n) => ({ ...n, read: opened.has(notificationKey(n)) }));
    if (bell.open) markSeen();                   // something arrived while the bell is open: the person is looking at it right now
    bell.ringing = unreadCount() > before;
    renderBell();
  } catch (error) { /* the bell is a nice extra. If it fails, the page still works */ }
}

function renderBell() {
  const unread = unreadCount();
  const button = $("#bell-btn");
  button.innerHTML = `${iconSvg("bell")}${unread ? `<span class="bell-count">${unread > 9 ? "9+" : unread}</span>` : ""}`;
  button.setAttribute("aria-label", unread ? `Notifications, ${unread} new` : "Notifications");
  button.setAttribute("aria-expanded", String(bell.open));
  button.classList.toggle("ring", bell.ringing && !bell.open);
  bell.ringing = false;

  const panel = $("#bell-panel");
  panel.hidden = !bell.open;
  if (!bell.open) return;
  const rows = bell.items.map((n) => `
    <button type="button" class="bell-item ${n.read && !bell.fresh.has(notificationKey(n)) ? "is-read" : ""}" data-action="open-notification" data-id="${esc(n.ticket_id)}" data-time="${esc(n.time)}">
      <span class="bell-dot" aria-hidden="true"></span>
      <span class="bell-text"><span>${esc(n.message)}</span><time>${formatTime(n.time)}</time></span>
    </button>`).join("");
  panel.innerHTML = `
    <div class="bell-head"><strong>Notifications</strong><span class="muted small">Latest ${NOTIFICATION_LIMIT}</span></div>
    <div class="bell-list">${rows || '<p class="bell-empty muted">Nothing new yet.</p>'}</div>`;
}

/* Everything in the bell counts as read now. The ones that were new are remembered in `fresh`, to stay in bold until it closes. */
function markSeen() {
  const opened = openedKeys() || new Set();
  bell.items.forEach((n) => {
    if (!n.read) bell.fresh.add(notificationKey(n));
    n.read = true;
    opened.add(notificationKey(n));
  });
  saveOpenedKeys(opened);
}

function toggleBell() {
  bell.open = !bell.open;
  bell.fresh = new Set();
  if (bell.open) markSeen();                     // clicking the bell is enough: the red number goes away at once
  renderBell();
}

function closeBell() {
  if (!bell.open) return;
  bell.open = false;
  bell.fresh = new Set();
  renderBell();
}

/* Opening a notification: it counts as read at once, the bell closes, and the ticket is shown on the dashboard. */
function openNotification(ticketId, time) {
  const opened = openedKeys() || new Set();
  opened.add(`${ticketId}|${time}`);
  saveOpenedKeys(opened);
  bell.items.forEach((n) => { if (notificationKey(n) === `${ticketId}|${time}`) n.read = true; });
  bell.open = false;
  bell.fresh = new Set();
  renderBell();
  state.selectedId = ticketId;
  state.search = null;
  goToView("dashboard");
}
