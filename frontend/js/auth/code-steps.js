"use strict";

/* The two steps of Create account and Forgot password.
   Step 1 asks for the email and sends a code. Step 2 asks for the code and the rest.   Style: css/auth.css */

const RESEND_SECONDS = 60;
let resendTimer = null;

function showStep(number) {
  $("#step-email").hidden = number !== 1;
  $("#step-details").hidden = number !== 2;
  (number === 1 ? $("#email") : $("#code")).focus();
}

/* The "Send the code again" button waits a minute, like the server does. */
function startResendTimer() {
  const button = $("#resend-btn");
  let left = RESEND_SECONDS;
  button.disabled = true;
  clearInterval(resendTimer);
  resendTimer = setInterval(() => {
    left -= 1;
    if (left <= 0) {
      clearInterval(resendTimer);
      button.disabled = false;
      button.textContent = "Send the code again";
    } else {
      button.textContent = `Send the code again (${left})`;
    }
  }, 1000);
  button.textContent = `Send the code again (${left})`;
}

/* Ask the server to email a code. `url` says for what (create account, or forgot password). */
async function sendCode(url, email, errorBox, button) {
  errorBox.textContent = "";
  button.disabled = true;
  button.classList.add("is-loading");
  try {
    await post(url, { email });
    return true;
  } catch (problem) {
    errorBox.textContent = problem.message;
    return false;
  } finally {
    button.disabled = false;
    button.classList.remove("is-loading");
  }
}

function initResendAndChange(url, getEmail) {
  $("#change-email").addEventListener("click", () => showStep(1));
  $("#resend-btn").addEventListener("click", async () => {
    const sent = await sendCode(url, getEmail(), $("#form-error"), $("#resend-btn"));
    if (sent) { startResendTimer(); toast("A new code was sent."); }
  });
}
