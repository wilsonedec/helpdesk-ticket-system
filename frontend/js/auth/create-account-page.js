"use strict";

/* Create account (faculty and staff in the roster).
   Step 1: type your employee ID. Your first name and last name are filled in from the roster, and you can fix them if the
           administrator typed them wrong. Then type your email, and a code is sent to it.
   Step 2: type the code and choose a password. The account then waits for the administrator to approve it.
           The name you give is saved in your account, in the roster, and the administrator sees it.
   Only people the administrator put in the roster have an employee ID that is found, so strangers cannot sign up. */

const SEND_URL = "/api/auth/signup/send-code";
const LOOKUP_WAIT_MS = 400;                       // wait until the person stops typing before asking the server
let email = "";
let firstName = "";                               // the name as the person confirmed or fixed it
let lastName = "";
let person = null;                                // the person found for the employee ID that is typed now
let lookupTimer = null;
let lookupRound = 0;                              // so a slow answer for an old ID is ignored

initPasswordFields();
initResendAndChange(SEND_URL, () => ({ email, employee_id: person ? person.employee_id : "" }));

/* The name boxes are filled in when the ID is found, and the person can type in them. Without a found ID they stay locked. */
function showName(found) {
  for (const [id, value] of [["#first-name", found && found.first_name], ["#last-name", found && found.last_name]]) {
    $(id).value = value || "";
    $(id).disabled = !found;
  }
  $("#name-hint").hidden = !found;
}

/* The card under the employee ID: green with the person's initials when the ID is found, red when it is not. */
function showCard(kind, found, text) {
  const card = $("#lookup-card");
  card.hidden = !kind;
  if (!kind) { card.innerHTML = ""; return; }
  card.className = `lookup-result ${kind}`;
  if (kind === "ok") {
    const initials = `${found.first_name[0] || ""}${found.last_name[0] || ""}`.toUpperCase();
    card.innerHTML = `<span class="lookup-avatar">${initials}</span>
      <span class="lookup-text"><strong>${esc(found.full_name)}</strong><span>${found.building ? `${esc(found.building)}, found` : "Found"} in the roster</span></span>`;
  } else {
    card.innerHTML = `<span class="lookup-avatar lookup-avatar-bad" aria-hidden="true">!</span><span class="lookup-text"><span>${esc(text)}</span></span>`;
  }
}

async function lookUp(employeeId) {
  const round = ++lookupRound;
  try {
    const found = await api(`/api/auth/signup/lookup?employee_id=${encodeURIComponent(employeeId)}`);
    if (round !== lookupRound) return null;
    person = found;
    showName(found);
    showCard("ok", found);
  } catch (problem) {
    if (round !== lookupRound) return null;
    person = null;
    showName(null);
    showCard("bad", null, problem.message);
  }
  return person;
}

$("#employee-id").addEventListener("input", () => {
  clearTimeout(lookupTimer);
  lookupRound += 1;                                // an answer for the old text is not wanted any more
  person = null;
  showName(null);
  showCard(null);
  const typed = $("#employee-id").value.trim();
  if (typed.length >= 3) lookupTimer = setTimeout(() => lookUp(typed), LOOKUP_WAIT_MS);
});

$("#email-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const error = $("#email-error");
  error.textContent = "";
  const typed = $("#employee-id").value.trim();
  if (!typed) { error.textContent = "Type your employee ID first."; return; }
  if (!person) {                                   // the person pressed the button before the check finished
    clearTimeout(lookupTimer);
    await lookUp(typed);
    if (!person) { error.textContent = "Your employee ID was not found. Check it, or ask your administrator."; return; }
  }
  firstName = $("#first-name").value.trim().replace(/\s+/g, " ");
  lastName = $("#last-name").value.trim().replace(/\s+/g, " ");
  if (!firstName) { error.textContent = "Type your first name."; $("#first-name").focus(); return; }
  if (!lastName) { error.textContent = "Type your last name."; $("#last-name").focus(); return; }
  email = $("#email").value.trim().toLowerCase();
  if (!email) { error.textContent = "Enter your email address."; return; }
  if (!await sendCode(SEND_URL, { email, employee_id: person.employee_id }, error, $("#send-btn"))) return;
  $("#sent-to").textContent = email;
  $("#who-name").textContent = `${firstName} ${lastName}`;
  $("#who-id").textContent = `ID ${person.employee_id}`;
  showStep(2);
  startResendTimer();
});

$("#details-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const error = $("#form-error");
  error.textContent = "";
  const data = {
    email, code: $("#code").value.trim(), employee_id: person ? person.employee_id : "", first_name: firstName, last_name: lastName,
    password: $("#password").value, confirm: $("#confirm").value,
  };
  if (!data.employee_id) { error.textContent = "Go back and type your employee ID."; return; }
  if (!/^\d{6}$/.test(data.code)) { error.textContent = "Type the 6 digit code from the email."; return; }
  const problem = passwordProblem();
  if (problem) { error.textContent = problem; return; }

  const button = $("#submit-btn");
  button.disabled = true;
  button.classList.add("is-loading");
  try {
    await post("/api/auth/signup", data);
    showScreenOverlay("Request sent!", "The administrator will approve your account. We will email you.", "check");
    await wait(2200);
    window.location.href = "/login?requested=1";
  } catch (problem) {
    error.textContent = problem.message;
    button.disabled = false;
    button.classList.remove("is-loading");
  }
});
