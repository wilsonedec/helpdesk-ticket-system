"use strict";

/* Forgot password. Step 1: type the email of your account, and a code is sent to it.
   Step 2: type the code and choose a new password. The answer of step 1 is the same for every email,
   so nobody can use this page to find out who has an account. */

const SEND_URL = "/api/auth/forgot/send-code";
let email = "";

initPasswordFields();
initResendAndChange(SEND_URL, () => email);

$("#email-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  email = $("#email").value.trim().toLowerCase();
  if (!email) { $("#email-error").textContent = "Enter your email address."; return; }
  if (!await sendCode(SEND_URL, email, $("#email-error"), $("#send-btn"))) return;
  $("#sent-to").textContent = email;
  showStep(2);
  startResendTimer();
});

$("#details-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const error = $("#form-error");
  error.textContent = "";
  const data = { email, code: $("#code").value.trim(), password: $("#password").value, confirm: $("#confirm").value };
  if (!/^\d{6}$/.test(data.code)) { error.textContent = "Type the 6 digit code from the email."; return; }
  const problem = passwordProblem();
  if (problem) { error.textContent = problem; return; }

  const button = $("#submit-btn");
  button.disabled = true;
  button.classList.add("is-loading");
  try {
    await post("/api/auth/forgot/reset", data);
    showScreenOverlay("Password changed!", "You can log in with the new password now.", "check");
    await wait(1500);
    window.location.href = "/login?reset=1";
  } catch (problem) {
    error.textContent = problem.message;
    button.disabled = false;
    button.classList.remove("is-loading");
  }
});
