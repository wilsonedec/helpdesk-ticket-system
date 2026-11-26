"use strict";

/* What the buttons of the Tools page do (administrator): sample tickets, speed test, clean up, reset. */

function loadSamples(button) {
  return perform(() => post("/api/admin/seed", { count: 1000 }), {
    button,
    confirm: { title: "Load 1,000 sample tickets?", message: "Use this only to test the system. The sample tickets are marked, so you can delete just them later with Delete sample tickets.", confirmLabel: "Yes, load them" },
    success: () => ({ title: "Sample tickets loaded", message: "1,000 sample tickets were added. Try searching, filtering and processing them." }),
  });
}

/* Delete only the tickets that came from Load sample tickets. Real tickets stay. */
/* Sends a test message to the administrator's own email, to check that Gmail works. */
function sendTestEmail(button) {
  if (!state.me.email) {
    showAlert({ title: "Set your email first", message: "Open Users and press Email on your own account, then try again." });
    return;
  }
  return perform(() => post("/api/admin/mail/test", {}), {
    button,
    success: (r) => ({ title: "Test email sent", message: `${r.message} It may take a minute to arrive. Check the spam folder too.` }),
  });
}

function removeSamples(button) {
  const count = state.inside ? state.inside.sample_count : 0;
  return perform(async () => {
    const result = await del("/api/admin/samples");
    state.search = null;
    state.selectedId = null;
    return result;
  }, {
    button,
    confirm: {
      title: "Delete the sample tickets?",
      message: `${count.toLocaleString()} sample ${count === 1 ? "ticket" : "tickets"} will be deleted, with their notes and pictures. Your real tickets are kept.`,
      confirmLabel: "Yes, delete the samples",
      danger: true,
    },
    success: (r) => ({ title: "Sample tickets deleted", message: `${r.removed.toLocaleString()} sample ${r.removed === 1 ? "ticket was" : "tickets were"} deleted. Your real tickets were kept.` }),
  });
}

function runBenchmark(button) {
  state.bench = "running";
  renderBench();
  return perform(async () => { state.bench = await post("/api/admin/benchmark"); return state.bench; }, {
    button,
    success: () => ({ title: "Performance test finished", message: "The timings are shown below the buttons." }),
  });
}

function cleanUp(button) {
  return perform(() => post("/api/admin/cleanup"), {
    button,
    confirm: { title: "Clean up the database?", message: "Pictures that no ticket uses will be deleted, and the database file will be made smaller. Nothing else changes.", confirmLabel: "Yes, clean up" },
    success: (r) => ({ title: "Database cleaned", message: `${r.removed_pictures} unused ${r.removed_pictures === 1 ? "picture was" : "pictures were"} removed and the database file was compacted.` }),
  });
}

function resetTickets(button) {
  return perform(async () => {
    const result = await post("/api/admin/reset");
    state.search = null;
    state.selectedId = null;
    state.bench = null;
    state.tab = "waiting";
    state.page = 1;
    state.priority = null;
    state.building = "";
    state.feed = { items: [], hasMore: false, loading: false };
    return result;
  }, {
    button,
    confirm: { title: "Delete every ticket?", message: "All tickets, their pictures and notes, and the ticket history will be deleted. Accounts and the roster are kept. This cannot be undone.", confirmLabel: "Yes, delete all tickets", danger: true },
    success: () => ({ title: "All tickets deleted", message: "The system is empty again and ready for new tickets." }),
  });
}
