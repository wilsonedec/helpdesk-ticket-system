"use strict";

/* Password rules shown as a live checklist while the user types.
   The server checks the same rules again, so these hints are only a help. */

const PASSWORD_RULES = [
  { label: "At least 8 characters", test: (p) => p.length >= 8 },
  { label: "One uppercase letter", test: (p) => /[A-Z]/.test(p) },
  { label: "One lowercase letter", test: (p) => /[a-z]/.test(p) },
  { label: "One number", test: (p) => /[0-9]/.test(p) },
];

function passwordRulesMet(password) {
  return PASSWORD_RULES.every((rule) => rule.test(password));
}

function renderPasswordHints(listElement, password) {
  listElement.innerHTML = PASSWORD_RULES
    .map((rule) => `<li class="${rule.test(password) ? "met" : ""}">${rule.label}</li>`)
    .join("");
}

function renderMatchHint(element, password, confirm) {
  if (!confirm) { element.textContent = ""; element.className = "match-hint"; return; }
  const same = password === confirm;
  element.textContent = same ? "The passwords match." : "The passwords do not match yet.";
  element.className = `match-hint ${same ? "ok" : "bad"}`;
}

/* The "Show" button next to a password field. */
function initPasswordToggles() {
  document.querySelectorAll("[data-toggle-password]").forEach((button) => {
    button.addEventListener("click", () => {
      const input = document.getElementById(button.dataset.togglePassword);
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.textContent = show ? "Hide" : "Show";
    });
  });
}

/* The password and confirm boxes of the account pages: the live checklist, the match message and the Show buttons. */
function initPasswordFields() {
  const password = document.getElementById("password");
  const confirm = document.getElementById("confirm");
  function refresh() {
    renderPasswordHints(document.getElementById("password-hints"), password.value);
    renderMatchHint(document.getElementById("match-hint"), password.value, confirm.value);
  }
  password.addEventListener("input", refresh);
  confirm.addEventListener("input", refresh);
  refresh();
  initPasswordToggles();
}

/* Why the password is not accepted yet, or "" when it is fine. */
function passwordProblem() {
  const password = document.getElementById("password").value;
  if (!passwordRulesMet(password)) return "Your password does not meet all the rules yet.";
  if (password !== document.getElementById("confirm").value) return "The two passwords do not match.";
  return "";
}
