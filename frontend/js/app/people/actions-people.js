"use strict";

/* What the buttons of the Users page do: switch tabs, approve or reject a request, disable or enable an account, remove from the roster. */

function switchUsersTab(tab) {
  state.usersTab = tab;
  refresh();
}

function toggleActive(button) {
  const enable = button.dataset.active === "true";
  const name = button.dataset.name;
  return perform(() => post(`/api/admin/accounts/${encodeURIComponent(button.dataset.key)}/active`, { active: enable }), {
    button,
    confirm: enable
      ? { title: `Enable ${name}?`, message: "They will be able to log in again.", confirmLabel: "Yes, enable" }
      : { title: `Disable ${name}?`, message: "They will not be able to log in until you enable the account again.", confirmLabel: "Yes, disable", danger: true },
    success: () => ({
      title: enable ? "Account enabled" : "Account disabled",
      message: `${name} ${enable ? "can log in again" : "can no longer log in"}.`,
    }),
  });
}

/* The email part of an Approve or Reject answer: said plainly, so the administrator knows if the person was told. */
function emailedSentence(result, name) {
  return result.emailed ? ` ${name} was told by email.` : ` The email could not be sent (${result.email_problem}). Please tell ${name} yourself.`;
}

/* The administrator lets the person in. They get an email, and they can log in. */
function approveAccount(button) {
  const name = button.dataset.name;
  return perform(() => post(`/api/admin/accounts/${encodeURIComponent(button.dataset.key)}/approve`), {
    button,
    confirm: { title: `Approve ${name}?`, message: "They will get an email and can log in right away.", confirmLabel: "Yes, approve" },
    success: (r) => ({ title: "Account approved", message: `${name} can now log in.${emailedSentence(r, name)}` }),
  });
}

/* The administrator says no. The request is removed, and the person stays in the roster so they can ask again. */
function rejectAccount(button) {
  const name = button.dataset.name;
  return perform(() => post(`/api/admin/accounts/${encodeURIComponent(button.dataset.key)}/reject`), {
    button,
    confirm: { title: `Reject ${name}?`, message: "The request is removed and they get an email. They stay in the roster, so they can ask again later.", confirmLabel: "Yes, reject", danger: true },
    success: (r) => ({ title: "Request rejected", message: `The request of ${name} was removed.${emailedSentence(r, name)}` }),
  });
}

/* Adds the CMDI faculty and staff list, database/cmdi_faculty.csv (people who are already in the roster are skipped). */
function loadCmdiList(button) {
  return perform(() => post("/api/admin/roster/cmdi"), {
    button,
    confirm: { title: "Load the CMDI faculty list?", message: "The people in database/cmdi_faculty.csv (employee ID and name) are added to the roster. Anyone already in the roster is skipped. You add their emails after.", confirmLabel: "Yes, load the list" },
    success: (r) => ({ title: "CMDI list loaded", message: `${r.added} people were added${r.skipped.length ? `, ${r.skipped.length} were skipped (already there, or a problem in the file)` : ""}. Now add each person's email with Edit.` }),
  });
}

function removeFromRoster(button) {
  const id = button.dataset.id;
  return perform(() => del(`/api/admin/roster/${encodeURIComponent(id)}`), {
    button,
    confirm: { title: `Remove ${id} from the roster?`, message: "This person will no longer be able to create an account.", confirmLabel: "Yes, remove", danger: true },
    success: () => ({ title: "Removed from the roster", message: `${id} was removed.` }),
  });
}
