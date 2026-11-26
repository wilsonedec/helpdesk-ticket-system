"use strict";

/* Render: draws the whole page. It calls the small render functions from the other files, one by one. */

let shownView = null;

/* When the view changes, its parts rise into place one after another. The class is removed again afterwards,
   so the live refresh never replays the animation.   Style: css/animations.css */
function playViewEntrance() {
  if (shownView === state.view) return;
  shownView = state.view;
  const el = $(`#view-${state.view}`);
  el.classList.remove("view-enter");
  void el.offsetWidth;                         // lets the browser notice the class was removed, so the animation can restart
  el.classList.add("view-enter");
  setTimeout(() => el.classList.remove("view-enter"), 1600);
}

function render() {
  if (!state.summary) return;

  renderNav();               // nav.js
  renderQueueCard();         // nav.js
  renderSidebarUser();       // nav.js
  renderHeader();            // nav.js
  renderBell();              // notifications.js

  for (const name of Object.keys(VIEW_ACCESS)) {
    $(`#view-${name}`).hidden = state.view !== name;
  }
  playViewEntrance();

  if (state.view === "dashboard") {
    const staff = isStaff();
    $("#staff-top").hidden = !staff;
    $("#staff-insights").hidden = !staff;
    renderKpis();                         // render-dashboard.js
    if (staff) {
      renderBanner();
      renderPriorityCard();
      renderHourlyCard();
      renderLongestCard();
    }
    renderTabs();                         // render-tickets.js
    renderBuildingFilter();
    renderChips();
    renderList();
    renderDetail();                       // render-details.js
    renderActivity();
    renderUndo();
  } else if (state.view === "users") {
    renderUsers();                        // render-people.js
  } else if (state.view === "audit") {
    renderAudit();                        // render-admin.js
  } else if (state.view === "tools") {
    renderTools();
  }
}
