"use strict";

/* What the buttons of the Users page do: switch tabs, disable or enable an account, remove from the roster. */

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

/* Adds the real CMDI faculty and staff names (people who are already in the roster are skipped). */
function loadCmdiList(button) {
  return perform(() => post("/api/admin/roster/cmdi"), {
    button,
    confirm: { title: "Load the CMDI faculty list?", message: "The names of the CMDI faculty and staff are added to the roster. Anyone already in the roster is skipped. You add their emails after.", confirmLabel: "Yes, load the list" },
    success: (r) => ({ title: "CMDI list loaded", message: `${r.added} people were added${r.skipped.length ? `, ${r.skipped.length} were already there` : ""}. Now add each person's email with Edit.` }),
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
