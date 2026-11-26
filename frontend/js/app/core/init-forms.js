"use strict";

/* Connects every pop-up form to its function. The file choosers (one hidden chooser serves every picture) are here too. */

/* One hidden file chooser is used for every picture. state.pictureTarget says what the picture is for. */
function initFileChoosers() {
  $("#picture-input").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    event.target.value = "";                              // so choosing the same file again still works
    const target = state.pictureTarget;
    state.pictureTarget = null;
    if (!file || !target) return;
    if (target === "new-ticket") return setNewTicketPicture(file);
    if (target === "photo") return setPhotoChoice(file);
    return uploadTicketPicture(target, file);
  });

  $("#csv-input").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    event.target.value = "";
    if (file) await setCsvChoice(file);
  });
}

/* Connect the forms. Called once from main.js. */
function initForms() {
  $("#ticket-form").addEventListener("submit", submitTicket);
  $("#staff-form").addEventListener("submit", submitStaff);
  $("#faculty-form").addEventListener("submit", submitFaculty);
  $("#email-form").addEventListener("submit", submitEmail);
  $("#import-form").addEventListener("submit", submitImport);
  $("#reset-form").addEventListener("submit", submitReset);
  $("#name-form").addEventListener("submit", submitName);
  $("#password-form").addEventListener("submit", submitPasswordChange);
  $("#photo-form").addEventListener("submit", submitPhoto);
  for (const [id, update] of [["#s-password", refreshStaffHints], ["#s-confirm", refreshStaffHints],
      ["#r-password", refreshResetHints], ["#r-confirm", refreshResetHints],
      ["#p-new", refreshNewPasswordHints], ["#p-confirm", refreshNewPasswordHints]]) {
    $(id).addEventListener("input", update);
  }
  $("#f-issue").addEventListener("input", (event) => { $("#f-issue-count").textContent = String(event.target.value.length); });
  initFileChoosers();
}
