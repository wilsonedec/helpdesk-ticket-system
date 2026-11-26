"use strict";

/* Alert dialogs: the pop-up that says "done" (or asks "are you sure?").
     showAlert({ title, message })        tells the user something was done
     confirmAction({ title, message })    asks yes or no. Returns a Promise that is true for yes.
   Both build the dialog themselves, so every page can use them. */

const ALERT_ICON_PATHS = {
  success: "M5 13l4 4L19 7",
  error: "M12 8v5 M12 17h.01",
  question: "M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3 M12 17h.01",
};

function alertDialogElement() {
  let dialog = document.getElementById("alert-dialog");
  if (!dialog) {
    dialog = document.createElement("dialog");
    dialog.id = "alert-dialog";
    dialog.className = "alert-dialog";
    dialog.setAttribute("aria-labelledby", "alert-title");
    dialog.setAttribute("aria-describedby", "alert-message");
    document.body.appendChild(dialog);
  }
  return dialog;
}

function openAlert({ type, title, message, confirmLabel, cancelLabel, danger }) {
  return new Promise((resolve) => {
    const dialog = alertDialogElement();
    dialog.innerHTML = `
      <div class="alert-body">
        <div class="alert-icon ${type}">
          <svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"
               stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${ALERT_ICON_PATHS[type]}"/></svg>
        </div>
        <h2 id="alert-title" class="alert-title">${esc(title)}</h2>
        <p id="alert-message" class="alert-message">${esc(message || "")}</p>
      </div>
      <div class="alert-actions">
        ${cancelLabel ? `<button type="button" class="btn" data-alert-cancel>${esc(cancelLabel)}</button>` : ""}
        <button type="button" class="btn ${danger ? "btn-danger-solid" : "btn-primary"}" data-alert-ok>${esc(confirmLabel)}</button>
      </div>`;

    let answer = false;
    const close = (value) => { answer = value; dialog.close(); };
    dialog.querySelector("[data-alert-ok]").addEventListener("click", () => close(true));
    const cancel = dialog.querySelector("[data-alert-cancel]");
    if (cancel) cancel.addEventListener("click", () => close(false));
    dialog.addEventListener("close", () => resolve(answer), { once: true });

    dialog.showModal();
    dialog.querySelector("[data-alert-ok]").focus();
  });
}

function showAlert({ title, message, type = "success", button = "OK" }) {
  return openAlert({ type, title, message, confirmLabel: button });
}

function confirmAction({ title, message, confirmLabel = "Confirm", cancelLabel = "Cancel", danger = false }) {
  return openAlert({ type: "question", title, message, confirmLabel, cancelLabel, danger });
}
