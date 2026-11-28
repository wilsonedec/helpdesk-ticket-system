"use strict";

/* The login page: a loading button, a shake when something is wrong, a welcome screen when it works,
   and a "you have been logged out" note after logging out.   Style: css/auth.css */

initPasswordToggles();

const card = $(".auth-card");

/* A note after logging out, asking for an account or resetting a password. */
const arrivedFrom = new URLSearchParams(window.location.search);
const note = $("#logged-out-note");
if (arrivedFrom.get("out")) {
  note.hidden = false;
} else if (arrivedFrom.get("requested")) {
  note.textContent = "Your request was sent to the administrator. We will email you when your account is approved.";
  note.hidden = false;
} else if (arrivedFrom.get("created")) {
  note.textContent = `Your account is ready. Your username is ${arrivedFrom.get("created")}. You can also log in with your email.`;
  note.hidden = false;
} else if (arrivedFrom.get("reset")) {
  note.textContent = "Your password was changed. Log in with the new password.";
  note.hidden = false;
}
if (!note.hidden) window.history.replaceState(null, "", "/login");   // so a refresh does not show the note again

function showProblem(message) {
  $("#form-error").textContent = message;
  card.classList.remove("shake");
  void card.offsetWidth;                                      // lets the browser notice the class was removed, so the shake can replay
  card.classList.add("shake");
}

$("#login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = $("#submit-btn");
  $("#form-error").textContent = "";

  const username = $("#username").value.trim();
  const password = $("#password").value;
  if (!username || !password) { showProblem("Enter your username and your password."); return; }

  button.disabled = true;
  button.classList.add("is-loading");
  try {
    const result = await post("/api/auth/login", { username, password });
    const first = String(result.user.full_name || "").split(" ")[0];
    showScreenOverlay(`Welcome back${first ? `, ${first}` : ""}!`, "Opening your dashboard…", "check");
    await wait(1100);
    window.location.href = "/";
  } catch (problem) {
    showProblem(problem.message);
    button.disabled = false;
    button.classList.remove("is-loading");
    $("#password").select();
  }
});
