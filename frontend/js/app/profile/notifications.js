"use strict";

/* The bell in the page header, like the one on Facebook.
   - It shows the newest 15 notifications. When a 16th arrives, only the oldest one drops off.
   - The red number counts the ones you have not opened. Click a notification and it opens its ticket,
     the red number goes down at once, and the notification stays in the list (dimmed) as a record.
   - Staff are told about new tickets sent by others. Faculty are told when their own tickets change.
   The browser remembers which ones you opened.   Style: css/app-layout.css and css/animations.css */

const bell = { items: [], open: false, ringing: false };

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
    <button type="button" class="bell-item ${n.read ? "is-read" : ""}" data-action="open-notification" data-id="${esc(n.ticket_id)}" data-time="${esc(n.time)}">
      <span class="bell-dot" aria-hidden="true"></span>
      <span class="bell-text"><span>${esc(n.message)}</span><time>${formatTime(n.time)}</time></span>
    </button>`).join("");
  panel.innerHTML = `
    <div class="bell-head"><strong>Notifications</strong>
      <button type="button" class="link-btn" data-action="mark-read" ${unread ? "" : "disabled"}>Mark all as read</button></div>
    <div class="bell-list">${rows || '<p class="bell-empty muted">Nothing new yet.</p>'}</div>`;
}

function toggleBell() {
  bell.open = !bell.open;
  renderBell();
}

function closeBell() {
  if (!bell.open) return;
  bell.open = false;
  renderBell();
}

function markAllRead() {
  const opened = openedKeys() || new Set();
  bell.items.forEach((n) => { n.read = true; opened.add(notificationKey(n)); });
  saveOpenedKeys(opened);
  renderBell();
}

/* Opening a notification: it counts as read at once, the bell closes, and the ticket is shown on the dashboard. */
function openNotification(ticketId, time) {
  const opened = openedKeys() || new Set();
  opened.add(`${ticketId}|${time}`);
  saveOpenedKeys(opened);
  bell.items.forEach((n) => { if (notificationKey(n) === `${ticketId}|${time}`) n.read = true; });
  bell.open = false;
  renderBell();
  state.selectedId = ticketId;
  state.search = null;
  goToView("dashboard");
}
