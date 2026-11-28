"use strict";

/* The first-time setup page. The account created here is the administrator.
   The email is optional, but with it the administrator can use Forgot password too. */

initPasswordFields();

$("#account-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const error = $("#form-error");
  error.textContent = "";
  const data = {
    first_name: $("#first-name").value, last_name: $("#last-name").value, username: $("#username").value, email: $("#email").value,
    password: $("#password").value, confirm: $("#confirm").value,
  };
  const problem = passwordProblem();
  if (problem) { error.textContent = problem; return; }

  const button = $("#submit-btn");
  button.disabled = true;
  button.classList.add("is-loading");
  try {
    await post("/api/auth/setup", data);
    showScreenOverlay("Your helpdesk is ready!", "Opening the dashboard…", "check");
    await wait(1500);
    window.location.href = "/";
  } catch (problem) {
    error.textContent = problem.message;
    button.disabled = false;
    button.classList.remove("is-loading");
  }
});
