"use strict";

/* Create account (faculty and staff in the roster).
   Step 1: type your email, and a code is sent to it.
   Step 2: choose your name from the list, type the code and choose a password.
   Only people the administrator put in the roster have a name to choose, so strangers cannot sign up. */

const SEND_URL = "/api/auth/signup/send-code";
let email = "";

initPasswordFields();
initResendAndChange(SEND_URL, () => email);

async function loadPeople() {
  const select = $("#person");
  try {
    const { people } = await api("/api/auth/signup/people");
    select.innerHTML = people.length
      ? '<option value="">Choose your name</option>' + people.map((p) =>
        `<option value="${esc(p.key)}">${esc(p.full_name)}${p.position ? ` (${esc(p.position)})` : ""}</option>`).join("")
      : '<option value="">No names left on the list</option>';
  } catch (problem) {
    select.innerHTML = '<option value="">The list could not be loaded</option>';
  }
}

$("#email-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  email = $("#email").value.trim().toLowerCase();
  if (!email) { $("#email-error").textContent = "Enter your email address."; return; }
  if (!await sendCode(SEND_URL, email, $("#email-error"), $("#send-btn"))) return;
  $("#sent-to").textContent = email;
  await loadPeople();
  showStep(2);
  startResendTimer();
});

$("#details-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const error = $("#form-error");
  error.textContent = "";
  const data = { email, code: $("#code").value.trim(), employee_id: $("#person").value, password: $("#password").value, confirm: $("#confirm").value };
  if (!data.employee_id) { error.textContent = "Choose your name from the list."; return; }
  if (!/^\d{6}$/.test(data.code)) { error.textContent = "Type the 6 digit code from the email."; return; }
  const problem = passwordProblem();
  if (problem) { error.textContent = problem; return; }

  const button = $("#submit-btn");
  button.disabled = true;
  button.classList.add("is-loading");
  try {
    const result = await post("/api/auth/signup", data);
    showScreenOverlay("Account created!", "Taking you to the login page…", "check");
    await wait(1400);
    window.location.href = `/login?created=${encodeURIComponent(result.user.username)}`;
  } catch (problem) {
    error.textContent = problem.message;
    button.disabled = false;
    button.classList.remove("is-loading");
  }
});
