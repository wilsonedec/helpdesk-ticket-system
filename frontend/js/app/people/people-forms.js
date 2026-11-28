"use strict";

/* The pop-ups of the Users page (administrator): add IT staff, add faculty to the roster, import a CSV file, reset a password.   Style: css/dialogs.css */

function refreshStaffHints() {
  renderPasswordHints($("#s-hints"), $("#s-password").value);
  renderMatchHint($("#s-match"), $("#s-password").value, $("#s-confirm").value);
}

function openStaffDialog() {
  $("#staff-form").reset();
  $("#staff-error").textContent = "";
  refreshStaffHints();
  $("#staff-dialog").showModal();
  $("#s-first").focus();
}

async function submitStaff(event) {
  event.preventDefault();
  const data = {
    first_name: $("#s-first").value,
    last_name: $("#s-last").value,
    username: $("#s-username").value,
    email: $("#s-email").value,
    password: $("#s-password").value,
    confirm: $("#s-confirm").value,
  };
  if (!passwordRulesMet(data.password)) { $("#staff-error").textContent = "The password does not meet all the rules yet."; return; }
  if (data.password !== data.confirm) { $("#staff-error").textContent = "The two passwords do not match."; return; }
  try {
    const result = await post("/api/admin/staff", data);
    $("#staff-dialog").close();
    await refresh();
    showAlert({ title: "Staff account created", message: `${result.user.full_name} can now log in as ${result.user.username}.` });
  } catch (error) {
    $("#staff-error").textContent = error.message;
  }
}

/* Add a person to the roster, or (with `entry`) edit one who has no account yet. */
async function openFacultyDialog(entry) {
  await loadPresets();
  $("#faculty-form").reset();
  $("#faculty-error").textContent = "";
  const editing = Boolean(entry);
  $("#faculty-dialog-title").textContent = editing ? "Edit person in the roster" : "Add faculty to the roster";
  $("#fa-submit").textContent = editing ? "Save changes" : "Add to roster";
  $("#fa-key").value = editing ? entry.key : "";
  $("#fa-id").value = editing ? entry.employee_id : "";
  $("#fa-id").disabled = editing;                                  // the employee ID is the key, so it does not change
  $("#fa-first").value = editing ? entry.first_name : "";
  $("#fa-initial").value = editing ? entry.middle_initial : "";
  $("#fa-last").value = editing ? entry.last_name : "";
  $("#fa-position").value = editing ? entry.position : "";
  $("#fa-email").value = editing ? entry.email : "";
  const inRoster = [...new Set(state.roster.map((p) => p.building))].filter((b) => b && !state.presets.some((n) => n.toLowerCase() === b.toLowerCase())).sort();
  fillBuildingSelect($("#fa-building"), state.presets.concat(inRoster), editing ? entry.building : "", "No office (choose when sending a ticket)");
  $("#faculty-dialog").showModal();
  (editing ? $("#fa-first") : $("#fa-id")).focus();
}

async function submitFaculty(event) {
  event.preventDefault();
  const key = $("#fa-key").value;
  const data = {
    employee_id: $("#fa-id").value.trim(), first_name: $("#fa-first").value, middle_initial: $("#fa-initial").value, last_name: $("#fa-last").value,
    building: $("#fa-building").value, position: $("#fa-position").value, email: $("#fa-email").value,
  };
  try {
    const entry = key ? await api(`/api/admin/roster/${encodeURIComponent(key)}`, { method: "PUT", body: JSON.stringify(data) })
      : await post("/api/admin/roster", data);
    $("#faculty-dialog").close();
    await refresh();
    showAlert(key
      ? { title: "Saved", message: `${entry.full_name} was updated.` }
      : { title: "Added to the roster", message: `${entry.full_name} can now ask for an account with the employee ID ${entry.employee_id}. That is also their username.` });
  } catch (error) {
    $("#faculty-error").textContent = error.message;
  }
}

/* Set (or remove) the email of an account. */
function openEmailDialog(key, name, email) {
  state.emailTarget = key;
  $("#email-who").textContent = name;
  $("#em-email").value = email || "";
  $("#email-error").textContent = "";
  $("#email-dialog").showModal();
  $("#em-email").focus();
}

async function submitEmail(event) {
  event.preventDefault();
  try {
    const result = await post(`/api/admin/accounts/${encodeURIComponent(state.emailTarget)}/email`, { email: $("#em-email").value });
    $("#email-dialog").close();
    await refresh();
    showAlert({ title: "Email saved", message: result.user.email ? `${result.user.full_name} can use Forgot password with ${result.user.email}.` : `The email of ${result.user.full_name} was removed.` });
  } catch (error) {
    $("#email-error").textContent = error.message;
  }
}

let csvText = null;

function openImportDialog() {
  csvText = null;
  $("#import-name").textContent = "No file chosen";
  $("#import-result").hidden = true;
  $("#import-error").textContent = "";
  $("#import-submit").disabled = true;
  $("#import-dialog").showModal();
}

async function setCsvChoice(file) {
  $("#import-error").textContent = "";
  $("#import-result").hidden = true;
  if (file.size > 300 * 1024) { $("#import-error").textContent = "That file is too big."; return; }
  csvText = await file.text();
  $("#import-name").textContent = file.name;
  $("#import-submit").disabled = false;
}

async function submitImport(event) {
  event.preventDefault();
  if (csvText === null) return;
  $("#import-error").textContent = "";
  try {
    const result = await post("/api/admin/roster/import", { csv: csvText });
    csvText = null;
    $("#import-submit").disabled = true;
    await refresh();
    const problems = result.skipped.map((s) => `<li>Line ${s.line}: ${esc(s.reason)}</li>`).join("");
    const box = $("#import-result");
    box.hidden = false;
    box.innerHTML = `<p><strong>${result.added}</strong> added, <strong>${result.skipped.length}</strong> skipped.</p>${problems ? `<ul>${problems}</ul>` : ""}`;
    if (result.skipped.length === 0) $("#import-dialog").close();
    showAlert({
      title: "Roster imported",
      message: `${result.added} ${result.added === 1 ? "person was" : "people were"} added.${result.skipped.length ? ` ${result.skipped.length} ${result.skipped.length === 1 ? "row was" : "rows were"} skipped. The list is shown in the window.` : ""}`,
    });
  } catch (error) {
    $("#import-error").textContent = error.message;
  }
}

function refreshResetHints() {
  renderPasswordHints($("#r-hints"), $("#r-password").value);
  renderMatchHint($("#r-match"), $("#r-password").value, $("#r-confirm").value);
}

function openResetDialog(button) {
  state.resetTarget = { key: button.dataset.key, name: button.dataset.name };
  $("#reset-form").reset();
  $("#reset-error").textContent = "";
  $("#reset-who").textContent = `Set a new password for ${state.resetTarget.name}.`;
  refreshResetHints();
  $("#reset-dialog").showModal();
  $("#r-password").focus();
}

async function submitReset(event) {
  event.preventDefault();
  const data = { password: $("#r-password").value, confirm: $("#r-confirm").value };
  if (!passwordRulesMet(data.password)) { $("#reset-error").textContent = "The password does not meet all the rules yet."; return; }
  if (data.password !== data.confirm) { $("#reset-error").textContent = "The two passwords do not match."; return; }
  try {
    await post(`/api/admin/accounts/${encodeURIComponent(state.resetTarget.key)}/password`, data);
    $("#reset-dialog").close();
    showAlert({ title: "Password reset", message: `${state.resetTarget.name} can log in with the new password.` });
  } catch (error) {
    $("#reset-error").textContent = error.message;
  }
}
