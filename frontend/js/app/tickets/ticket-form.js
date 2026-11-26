"use strict";

/* The New ticket pop-up: the building list, the picture, and sending the ticket.   Style: css/dialogs.css */

function chooseNewTicketPicture() {
  state.pictureTarget = "new-ticket";
  $("#picture-input").click();
}

let newPictureUrl = null;

function showNewTicketPicture() {
  const thumb = $("#f-picture-thumb");
  if (newPictureUrl) { URL.revokeObjectURL(newPictureUrl); newPictureUrl = null; }
  if (!state.newPicture) {
    thumb.hidden = true;
    $("#f-picture-name").textContent = "No picture chosen (optional)";
    return;
  }
  newPictureUrl = URL.createObjectURL(state.newPicture.blob);
  thumb.hidden = false;
  thumb.style.backgroundImage = `url("${newPictureUrl}")`;
  $("#f-picture-name").textContent = `${state.newPicture.name} (${Math.max(1, Math.round(state.newPicture.blob.size / 1024))} KB)`;
}

async function setNewTicketPicture(file) {
  try {
    state.newPicture = { blob: await preparePicture(file), name: file.name };
    $("#ticket-error").textContent = "";
  } catch (error) {
    state.newPicture = null;
    $("#ticket-error").textContent = error.message;
  }
  showNewTicketPicture();
}

/* The building list people pick from (buildings.txt). If it cannot be loaded, the last list is used. */
async function loadPresets() {
  try { state.presets = (await api("/api/building-presets")).buildings; } catch (error) { /* keep the last list */ }
}

/* Fill a drop-down with the buildings. A building that is not in the list (an old ticket, an old roster entry) is added. */
function fillBuildingSelect(select, names, current, placeholder) {
  const list = current && !names.some((n) => n.toLowerCase() === current.toLowerCase()) ? [current].concat(names) : names;
  select.innerHTML = `<option value="">${esc(placeholder)}</option>` + list.map((n) => `<option value="${esc(n)}">${esc(n)}</option>`).join("");
  select.value = current || "";
}

async function openTicketDialog() {
  await loadPresets();
  const staff = isStaff();
  $("#ticket-form").reset();
  state.newPicture = null;
  showNewTicketPicture();
  $("#ticket-error").textContent = "";
  $("#reporter-field").hidden = !staff;                  // faculty always report for themselves
  const building = $("#f-building");
  const fixed = !staff && Boolean(state.me.building);    // faculty use the building from their account
  fillBuildingSelect(building, state.presets, fixed ? state.me.building : "", "Choose a building");
  building.disabled = fixed;                              // a disabled list still gives its value to the form
  building.classList.toggle("is-locked", fixed);
  $("#f-building-note").hidden = !fixed;
  const chip = $("#reporter-chip");
  chip.hidden = staff;
  chip.innerHTML = staff ? "" : `${avatarHtml(state.me, "small")}<span>Reporting as <strong>${esc(state.me.full_name)}</strong></span>`;
  $("#f-issue-count").textContent = "0";
  $("#ticket-dialog").showModal();
  (fixed ? $("#f-room") : building).focus();
}

async function submitTicket(event) {
  event.preventDefault();
  const staff = isStaff();
  const data = {
    issue: $("#f-issue").value,
    reporter: staff ? $("#f-reporter").value : "",
    building: $("#f-building").value,
    room: $("#f-room").value,
    priority: (document.querySelector('input[name="f-priority"]:checked') || {}).value,
  };
  let ticket;
  try {
    ticket = await post("/api/tickets", data);
  } catch (error) {
    $("#ticket-error").textContent = error.message;
    return;
  }

  // The ticket exists now. Send the picture (if there is one), then show the result.
  let pictureProblem = "";
  if (state.newPicture) {
    try { await postForm(`/api/tickets/${encodeURIComponent(ticket.id)}/picture`, pictureForm(state.newPicture.blob)); }
    catch (error) { pictureProblem = error.message; }
  }
  const hadPicture = Boolean(state.newPicture) && !pictureProblem;
  $("#ticket-dialog").close();
  state.newPicture = null;
  showNewTicketPicture();
  state.search = null;
  state.tab = "waiting";
  state.page = 1;
  state.priority = null;
  state.building = "";
  state.selectedId = ticket.id;
  if (state.view !== "dashboard") { goToView("dashboard"); } else { await refresh(); }

  if (pictureProblem) {
    showAlert({ type: "error", title: "Ticket added, but not the picture",
      message: `${ticket.id} was added. ${pictureProblem} Open the ticket and use Add picture to try again.` });
  } else {
    showAlert({ title: "Ticket added",
      message: `${ticket.id} was added and is number ${ticket.queue_position} in line.${hadPicture ? " The picture was attached." : ""}` });
  }
}
