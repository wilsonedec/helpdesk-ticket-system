"use strict";

/* The export buttons of the Audit trail page. */

function exportAudit(format) {
  window.location.href = `/api/admin/audit/export?category=${state.audit.category}&format=${format}`;
  toast(`Your ${format.toUpperCase()} download is starting.`);
}
