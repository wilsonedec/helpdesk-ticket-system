"use strict";

/* The pop-ups about yourself: edit your name, change your password, change your photo.   Style: css/dialogs.css */

function openNameDialog() {
  $("#name-error").textContent = "";
  $("#n-first").value = state.me.first_name || "";
  $("#n-last").value = state.me.last_name || "";
  $("#name-dialog").showModal();
  $("#n-first").select();
}

async function submitName(event) {
  event.preventDefault();
  const first = $("#n-first").value.trim().replace(/\s+/g, " ");
  const last = $("#n-last").value.trim().replace(/\s+/g, " ");
  if (first === state.me.first_name && last === state.me.last_name) { $("#name-dialog").close(); return; }
  try {
    const result = await post("/api/auth/name", { first_name: first, last_name: last });
    state.me = result.user;
    $("#name-dialog").close();
    await refresh();
    showAlert({ title: "Name saved", message: `You are now shown as ${result.user.full_name}.` });
  } catch (error) {
    $("#name-error").textContent = error.message;
  }
}

function refreshNewPasswordHints() {
  renderPasswordHints($("#p-hints"), $("#p-new").value);
  renderMatchHint($("#p-match"), $("#p-new").value, $("#p-confirm").value);
}

function openPasswordDialog() {
  $("#password-form").reset();
  $("#password-error").textContent = "";
  refreshNewPasswordHints();
  $("#password-dialog").showModal();
  $("#p-current").focus();
}

async function submitPasswordChange(event) {
  event.preventDefault();
  const data = { current_password: $("#p-current").value, new_password: $("#p-new").value, confirm: $("#p-confirm").value };
  if (!passwordRulesMet(data.new_password)) { $("#password-error").textContent = "The new password does not meet all the rules yet."; return; }
  if (data.new_password !== data.confirm) { $("#password-error").textContent = "The two passwords do not match."; return; }
  try {
    await post("/api/auth/change-password", data);
    $("#password-dialog").close();
    showAlert({ title: "Password changed", message: "Use your new password the next time you log in." });
  } catch (error) {
    $("#password-error").textContent = error.message;
  }
}

let photoUrl = null;

function showPhotoPreview() {
  const box = $("#photo-preview");
  if (photoUrl) { URL.revokeObjectURL(photoUrl); photoUrl = null; }
  if (state.photoFile) {
    photoUrl = URL.createObjectURL(state.photoFile);
    box.innerHTML = `<span class="avatar large"><img src="${photoUrl}" alt="Your new photo"></span>`;
  } else {
    box.innerHTML = avatarHtml(state.me, "large");
  }
  $("#photo-save").disabled = !state.photoFile;
  $("#photo-remove").hidden = !state.me.has_photo;
}

function openPhotoDialog() {
  state.photoFile = null;
  $("#photo-error").textContent = "";
  showPhotoPreview();
  $("#photo-dialog").showModal();
}

function chooseMyPhoto() {
  state.pictureTarget = "photo";
  $("#picture-input").click();
}

async function setPhotoChoice(file) {
  try {
    state.photoFile = await preparePicture(file, { square: true, maxSide: 384 });
    $("#photo-error").textContent = "";
  } catch (error) {
    state.photoFile = null;
    $("#photo-error").textContent = error.message;
  }
  showPhotoPreview();
}

async function submitPhoto(event) {
  event.preventDefault();
  if (!state.photoFile) return;
  try {
    const result = await postForm("/api/auth/photo", pictureForm(state.photoFile));
    state.me = result.user;
    state.photoFile = null;
    $("#photo-dialog").close();
    await refresh();
    showAlert({ title: "Photo saved", message: "Your new photo is on your account." });
  } catch (error) {
    $("#photo-error").textContent = error.message;
  }
}

async function removeMyPhoto(button) {
  const sure = await confirmAction({ title: "Remove your photo?", message: "Your photo will be deleted. Your initials will show instead.", confirmLabel: "Yes, remove it", danger: true });
  if (!sure) return;
  button.disabled = true;
  try {
    const result = await del("/api/auth/photo");
    state.me = result.user;
    $("#photo-dialog").close();
    await refresh();
    showAlert({ title: "Photo removed", message: "Your photo was removed." });
  } catch (error) {
    $("#photo-error").textContent = error.message;
  } finally {
    button.disabled = false;
  }
}
