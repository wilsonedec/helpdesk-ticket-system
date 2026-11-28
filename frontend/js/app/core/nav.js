"use strict";

/* Navigation: the sidebar, the page header, and switching between views.
   Style: css/app-layout.css */

/* Who may open which view. */
const VIEW_ACCESS = {
  dashboard: () => true,
  users: () => isAdmin(),
  audit: () => isAdmin(),
  tools: () => isAdmin(),
};

function navItems() {
  const items = [{ view: "dashboard", label: isStaff() ? "Dashboard" : "My tickets", icon: "grid" }];
  if (isAdmin()) {
    items.push({ view: "users", label: "Users", icon: "users" });
    items.push({ view: "audit", label: "Audit trail", icon: "shield" });
    items.push({ view: "tools", label: "Tools", icon: "tool" });
  }
  return items;
}

function renderNav() {
  $("#nav").innerHTML = navItems().map((item) => `
    <a href="#/${item.view}" class="nav-link ${state.view === item.view ? "active" : ""}"
       data-view="${item.view}" ${state.view === item.view ? 'aria-current="page"' : ""}>
      ${iconSvg(item.icon)}<span>${item.label}</span>${item.view === "users" && state.pending > 0
        ? `<span class="nav-badge" title="${state.pending} new ${state.pending === 1 ? "account is" : "accounts are"} waiting for approval" aria-label="${state.pending} waiting for approval">${state.pending}</span>` : ""}
    </a>`).join("");
}

/* The small box in the sidebar with the numbers that matter right now. */
function renderQueueCard() {
  const s = state.summary;
  if (!s) return;
  const stats = isStaff()
    ? [["Waiting", s.waiting], ["Urgent", s.waiting_by_priority["1"]], ["In progress", s.in_progress]]
    : [["Waiting", s.waiting], ["In progress", s.in_progress], ["Resolved", s.resolved]];
  $("#queue-card").innerHTML = `
    <div class="queue-head">
      <span>${isStaff() ? "Queue now" : "Your tickets"}</span>
      <span class="live" title="Updates by itself when something changes"><span class="live-dot"></span>Live</span>
    </div>
    <div class="queue-stats">
      ${stats.map(([label, value]) => `<div><strong>${value}</strong><span>${label}</span></div>`).join("")}
    </div>`;
}

/* The account box at the bottom of the sidebar. The round picture opens the Change photo pop-up. */
function renderSidebarUser() {
  const me = state.me;
  $("#sidebar-user").innerHTML = `
    <div class="user-card">
      <button type="button" class="avatar-btn" data-action="change-photo" aria-label="Change your photo" title="Change your photo">
        ${avatarHtml(me)}<span class="avatar-badge">${iconSvg("camera", 11)}</span>
      </button>
      <div class="user-meta">
        <button type="button" class="user-name" data-action="edit-name" title="Edit your name">${esc(me.full_name)}<span class="user-name-edit">${iconSvg("edit", 12)}</span></button>
        <div class="user-role">${esc(me.role_label)}${me.building ? `, ${esc(me.building)}` : ""}</div>
      </div>
    </div>
    <div class="user-actions">
      <button type="button" class="btn-icon on-navy" data-theme-toggle aria-label="Switch between light and dark mode" title="Switch theme">${iconSvg("moon")}</button>
      <button type="button" class="btn-icon on-navy" data-action="edit-name" aria-label="Edit your name" title="Edit your name">${iconSvg("edit")}</button>
      <button type="button" class="btn-icon on-navy" data-action="change-password" aria-label="Change password" title="Change password">${iconSvg("key")}</button>
      <button type="button" class="logout-btn" data-action="logout">${iconSvg("logout")}<span>Log out</span></button>
    </div>`;
}

function greeting() {
  const hour = new Date().getHours();
  return hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
}

function dashboardSubtitle() {
  const date = new Date().toLocaleDateString("en-PH", { weekday: "long", month: "long", day: "numeric" });
  const s = state.summary;
  if (!s) return `${date}.`;
  if (!isStaff()) {
    return `${date}. ${s.waiting} of your tickets ${s.waiting === 1 ? "is" : "are"} waiting.`;
  }
  const urgent = s.waiting_by_priority["1"];
  return `${date}. ${s.waiting} ${s.waiting === 1 ? "ticket is" : "tickets are"} waiting${urgent ? `, ${urgent} urgent` : ""}.`;
}

/* The title and the buttons at the top change with the view. */
function renderHeader() {
  const view = state.view;
  const titles = {
    dashboard: [`${greeting()}, ${state.me.full_name.split(" ")[0]}`, dashboardSubtitle()],
    users: ["Users", "The IT staff accounts, the faculty roster, and the new accounts that wait for your approval."],
    audit: ["Audit trail", "Every login, account change and ticket action."],
    tools: ["Tools", "Sample data, a performance test, and a look inside the data structures."],
  };
  $("#page-title").textContent = titles[view][0];
  $("#page-subtitle").textContent = titles[view][1];

  const dashboard = view === "dashboard";
  const users = view === "users";
  $("#search-form").hidden = !dashboard;
  $("#new-btn").hidden = !dashboard;
  $("#history-btns").hidden = !(dashboard && isStaff());
  $("#add-staff-btn").hidden = !(users && state.usersTab === "accounts");
  $("#import-btn").hidden = !(users && state.usersTab === "roster");
  $("#add-faculty-btn").hidden = !(users && state.usersTab === "roster");
  $("#cmdi-btn").hidden = !(users && state.usersTab === "roster");
  $("#audit-filter").hidden = view !== "audit";
  $("#audit-filter").value = state.audit.category;
  $("#audit-csv-btn").hidden = view !== "audit";
  $("#audit-pdf-btn").hidden = view !== "audit";
  $("#bell-wrap").hidden = false;
}

/* The address bar decides the view (#/users, #/audit, ...), so the Back button works. */
function viewFromAddress() {
  const name = window.location.hash.replace("#/", "") || "dashboard";
  return name in VIEW_ACCESS && VIEW_ACCESS[name]() ? name : "dashboard";
}

function goToView(name) {
  const address = `#/${name}`;
  if (window.location.hash === address) { applyAddress(); } else { window.location.hash = address; }
}

function applyAddress() {
  state.view = viewFromAddress();
  state.search = null;
  bell.open = false;                 // the bell never stays open when you change panels
  refresh();
}
