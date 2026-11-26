"use strict";

/* Ticket actions: select, search, process, resolve, reopen, assign, priority, undo, notes, pictures, export.
   Every change asks "are you sure?" first (the `confirm` part) and ends with a "done" dialog (the `success` part). */

/* Find a ticket we already have on the screen (to write a clear question). */
function knownTicket(id) {
  const lists = [state.detail ? [state.detail] : [], state.list ? state.list.items : [],
    state.search ? state.search.items : [], state.summary && state.summary.next_up ? [state.summary.next_up] : []];
  for (const list of lists) {
    const found = list.find((t) => t.id === id);
    if (found) return found;
  }
  return null;
}

async function selectTicket(id) {
  state.selectedId = id;
  try {
    state.detail = await api(`/api/tickets/${encodeURIComponent(id)}`);
  } catch (error) {
    state.selectedId = null;
    state.detail = null;
    toast(error.message, true);
  }
  render();
  const card = $("#detail");
  card.classList.remove("swap");
  void card.offsetWidth;
  card.classList.add("swap");                            // the details slide in, so the change is easy to see
  if (state.detail && window.matchMedia("(max-width: 960px)").matches) {
    // On a phone or tablet the details sit below the list, so scroll down to them.
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    $("#detail").scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
  }
}

async function runSearch(query) {
  try {
    state.search = await api(`/api/search?q=${encodeURIComponent(query)}`);
    state.selectedId = null;
    state.detail = null;
    if (state.search.mode === "id" && state.search.items.length === 1) {
      await selectTicket(state.search.items[0].id);
    }
    await refresh();
  } catch (error) {
    toast(error.message, true);
  }
}

function processNext(button) {
  const next = state.summary.next_up;
  return perform(async () => {
    const ticket = await post("/api/process-next");
    state.selectedId = ticket.id;
    return ticket;
  }, {
    button,
    confirm: {
      title: "Process this ticket?",
      message: next ? `You will start working on ${next.id}: ${next.issue}.` : "You will start working on the next ticket in line.",
      confirmLabel: "Yes, process it",
    },
    success: (t) => ({ title: "Ticket processed", message: `You are now handling ${t.id}: ${t.issue}` }),
  });
}

function resolveTicket(button, id) {
  return perform(() => post(`/api/tickets/${encodeURIComponent(id)}/resolve`), {
    button,
    confirm: { title: `Mark ${id} as resolved?`, message: "The ticket will move to the Resolved list.", confirmLabel: "Yes, mark as resolved" },
    success: (t) => ({ title: "Ticket resolved", message: `${t.id} was marked as resolved.` }),
  });
}

function reopenTicket(button, id) {
  return perform(() => post(`/api/tickets/${encodeURIComponent(id)}/reopen`), {
    button,
    confirm: { title: `Reopen ${id}?`, message: "The ticket will go back in line.", confirmLabel: "Yes, reopen it" },
    success: (t) => ({ title: "Ticket reopened", message: `${t.id} is back in line at number ${t.queue_position}.` }),
  });
}

/* Giving a ticket to yourself. If another IT staff member has it, this is a handover: the history records who gave it up
   and who took it, so the record shows that the task was passed on. */
function assignTicket(button, id) {
  const before = state.detail && state.detail.id === id ? state.detail.handled_by : "";
  const handover = Boolean(before) && before !== state.me.full_name;
  return perform(() => post(`/api/tickets/${encodeURIComponent(id)}/assign`), {
    button,
    confirm: handover
      ? { title: `Take over ${id} from ${before}?`, message: `It will be recorded as a handover from ${before} to you, with the time. Its place in line does not change.`, confirmLabel: "Yes, take it over" }
      : { title: `Assign ${id} to yourself?`, message: "You will be shown as the person handling it. Its place in line does not change.", confirmLabel: "Yes, assign it to me" },
    success: (t) => handover
      ? { title: "Ticket taken over", message: `${t.id} was handed over from ${before} to you. You can see it in the ticket's History.` }
      : { title: "Ticket assigned", message: `${t.id} is now assigned to you.` },
  });
}

function changePriority(select) {
  const id = select.dataset.id;
  const from = state.detail ? state.detail.priority_label : "its current priority";
  const to = PRIORITY_LABELS[select.value];
  return perform(() => post(`/api/tickets/${encodeURIComponent(id)}/priority`, { priority: Number(select.value) }), {
    confirm: { title: `Change the priority of ${id}?`, message: `It will change from ${from} to ${to}, and move to a new place in line.`, confirmLabel: "Yes, change it" },
    success: (t) => ({ title: "Priority changed", message: `${t.id} is now ${t.priority_label} and number ${t.queue_position} in line.` }),
  });
}

function undoLast(button) {
  const label = state.summary.undo_label;
  return perform(() => post("/api/undo"), {
    button,
    confirm: {
      title: "Undo this action?",
      message: `Are you sure you want to undo “${label}”? The ticket will go back to how it was before.`,
      confirmLabel: "Yes, undo",
    },
    success: (result) => ({ title: "Undone", message: result.message }),
  });
}

function redoLast(button) {
  const label = state.summary.redo_label;
  return perform(() => post("/api/redo"), {
    button,
    confirm: {
      title: "Redo this action?",
      message: `Are you sure you want to do “${label}” again?`,
      confirmLabel: "Yes, redo",
    },
    success: (result) => ({ title: "Redone", message: result.message }),
  });
}

async function addNote(text) {
  const field = $("#note-input");
  field.value = "";                                      // so the refresh does not bring the text back
  const result = await perform(() => post(`/api/tickets/${encodeURIComponent(state.selectedId)}/notes`, { text }), {
    success: () => ({ title: "Note added", message: "Your note was saved on the ticket." }),
  });
  if (result === null && $("#note-input")) $("#note-input").value = text;       // it failed: give the text back
}

/* ---- pictures ---- */

function chooseExistingPicture(id) {
  state.pictureTarget = id;
  $("#picture-input").click();
}

async function uploadTicketPicture(id, file) {
  let blob;
  try {
    blob = await preparePicture(file);
  } catch (error) {
    toast(error.message, true);
    return;
  }
  await perform(() => postForm(`/api/tickets/${encodeURIComponent(id)}/picture`, pictureForm(blob)), {
    success: () => ({ title: "Picture saved", message: `The picture was added to ${id}.` }),
  });
}

function removePicture(button, id) {
  return perform(() => del(`/api/tickets/${encodeURIComponent(id)}/picture`), {
    button,
    confirm: { title: "Remove this picture?", message: `The picture will be deleted from ${id}.`, confirmLabel: "Yes, remove it", danger: true },
    success: () => ({ title: "Picture removed", message: `The picture was removed from ${id}.` }),
  });
}

/* ---- export ---- */

function exportTickets(format) {
  window.location.href = `/api/export?format=${format}`;
  toast(`Your ${format.toUpperCase()} download is starting.`);
}
