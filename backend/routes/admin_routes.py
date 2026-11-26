"""Administrator routes: staff accounts, the faculty roster, the audit trail, and the tools page."""
from datetime import datetime

from flask import Response, g, jsonify, request

from ..services.audit_trail import EXPORT_HEADERS
from ..services.accounts.email_check import clean_email
from ..settings import cmdi_roster_path
from ..tools.reports import rows_to_csv, rows_to_pdf


def register_admin_routes(app, tickets, accounts, audit, mailer, guards):
    def body():
        return request.get_json(silent=True) or {}

    def number(name, default):
        try:
            return int(request.args.get(name, default))
        except (TypeError, ValueError):
            return default

    def category():
        value = request.args.get("category", "all")
        return None if value == "all" else value

    # ---- staff accounts --------------------------------------------------
    @app.get("/api/admin/staff")
    @guards.admin_required
    def list_staff():
        return jsonify(accounts.list_staff_accounts())

    @app.post("/api/admin/staff")
    @guards.admin_required
    def create_staff():
        data = body()
        user = accounts.create_staff(g.user, data.get("full_name"), data.get("username"),
                                     data.get("password"), data.get("confirm"), data.get("email"))
        return jsonify({"user": user}), 201

    @app.post("/api/admin/accounts/<key>/email")
    @guards.admin_required
    def set_email(key):
        return jsonify({"user": accounts.set_email(g.user, key, body().get("email"))})

    @app.post("/api/admin/accounts/<key>/active")
    @guards.admin_required
    def set_active(key):
        return jsonify({"user": accounts.set_active(g.user, key, bool(body().get("active")))})

    @app.post("/api/admin/accounts/<key>/password")
    @guards.admin_required
    def reset_password(key):
        data = body()
        return jsonify({"user": accounts.reset_password(g.user, key, data.get("password"), data.get("confirm"))})

    # ---- faculty roster --------------------------------------------------
    @app.get("/api/admin/roster")
    @guards.admin_required
    def roster():
        return jsonify(accounts.roster_overview())

    @app.post("/api/admin/roster")
    @guards.admin_required
    def roster_add():
        data = body()
        entry = accounts.roster_add(g.user, data.get("employee_id"), data.get("full_name"), data.get("building"),
                                    data.get("position"), data.get("email"))
        return jsonify(entry), 201

    @app.put("/api/admin/roster/<employee_id>")
    @guards.admin_required
    def roster_update(employee_id):
        data = body()
        return jsonify(accounts.roster_update(g.user, employee_id, data.get("full_name"), data.get("building"),
                                              data.get("position"), data.get("email")))

    @app.post("/api/admin/roster/cmdi")
    @guards.admin_required
    def roster_cmdi():
        """Tools: add the real CMDI faculty and staff list. People who are already in the roster are skipped."""
        with open(cmdi_roster_path(), encoding="utf-8") as handle:
            return jsonify(accounts.roster_import(g.user, handle.read()))

    @app.post("/api/admin/roster/import")
    @guards.admin_required
    def roster_import():
        return jsonify(accounts.roster_import(g.user, body().get("csv")))

    @app.delete("/api/admin/roster/<employee_id>")
    @guards.admin_required
    def roster_remove(employee_id):
        return jsonify(accounts.roster_remove(g.user, employee_id))

    # ---- email (Gmail) ---------------------------------------------------
    @app.get("/api/admin/mail")
    @guards.admin_required
    def mail_status():
        return jsonify(mailer.status())

    @app.post("/api/admin/mail/test")
    @guards.admin_required
    def mail_test():
        """Send a test message to the administrator's own email, to see that Gmail works."""
        to = clean_email(body().get("email") or g.user.get("email"))
        mailer.send(to, "Helpdesk test email", "This is a test. If you can read this, Helpdesk can send emails.\n")
        return jsonify({"message": f"A test email was sent to {to}."})

    # ---- audit trail -----------------------------------------------------
    @app.get("/api/admin/audit")
    @guards.admin_required
    def audit_page():
        return jsonify(audit.page(category(), number("page", 1)))

    @app.get("/api/admin/audit/export")
    @guards.admin_required
    def audit_export():
        rows = audit.export_rows(category())
        if request.args.get("format") == "pdf":
            subtitle = f"{len(rows)} events. Exported by {g.user['full_name']} on {datetime.now():%Y-%m-%d %H:%M}."
            data = rows_to_pdf("Helpdesk audit trail", subtitle, EXPORT_HEADERS, rows, [2.2, 1.6, 1.2, 2.4, 6])
            return Response(data, mimetype="application/pdf",
                            headers={"Content-Disposition": "attachment; filename=helpdesk_audit_trail.pdf"})
        return Response(rows_to_csv(EXPORT_HEADERS, rows), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=helpdesk_audit_trail.csv"})

    # ---- tools -----------------------------------------------------------
    @app.get("/api/admin/inside")
    @guards.admin_required
    def inside():
        return jsonify(tickets.inside())

    @app.post("/api/admin/seed")
    @guards.admin_required
    def seed():
        return jsonify(tickets.seed(g.user, body().get("count", 1000))), 201

    @app.delete("/api/admin/samples")
    @guards.admin_required
    def remove_samples():
        return jsonify(tickets.remove_samples(g.user))

    @app.post("/api/admin/benchmark")
    @guards.admin_required
    def benchmark():
        return jsonify(tickets.run_benchmark())

    @app.post("/api/admin/reset")
    @guards.admin_required
    def reset():
        tickets.reset(g.user)
        return jsonify({"status": "cleared"})

    @app.post("/api/admin/cleanup")
    @guards.admin_required
    def cleanup():
        return jsonify(tickets.cleanup(g.user))
