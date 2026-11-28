"""Administrator routes: staff accounts, the faculty roster, the audit trail, and the tools page."""
from datetime import datetime

from flask import Response, g, jsonify, request

from ..errors import ServiceError
from ..services import emails
from ..services.audit_trail import EXPORT_HEADERS
from ..services.accounts.email_check import clean_email
from ..settings import cmdi_roster_path, use_https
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
        user = accounts.create_staff(g.user, data.get("first_name"), data.get("last_name"), data.get("username"),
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

    # ---- requests for an account (Create account) -----------------------------
    def login_address():
        """The address people open to log in, for the 'approved' email."""
        base = f"https://{request.host}" if use_https() else request.host_url.rstrip("/")
        return f"{base}/login"

    def tell(user, message):
        """Email the person about the decision. A problem with the email must not undo the decision."""
        if not user["email"]:
            return {"emailed": False, "email_problem": "This person has no email address."}
        try:
            subject, text, html = message
            mailer.send(user["email"], subject, text, html)
            return {"emailed": True}
        except ServiceError as problem:
            return {"emailed": False, "email_problem": problem.message}

    @app.get("/api/admin/pending-count")
    @guards.admin_required
    def pending_count():
        return jsonify({"count": accounts.pending_count()})

    @app.post("/api/admin/accounts/<key>/approve")
    @guards.admin_required
    def approve_account(key):
        user = accounts.approve(g.user, key)
        return jsonify({"user": user, **tell(user, emails.approved(user["full_name"], user["username"], login_address()))})

    @app.post("/api/admin/accounts/<key>/reject")
    @guards.admin_required
    def reject_account(key):
        user = accounts.reject(g.user, key)
        return jsonify({"user": user, **tell(user, emails.rejected(user["full_name"]))})

    # ---- faculty roster --------------------------------------------------
    @app.get("/api/admin/roster")
    @guards.admin_required
    def roster():
        return jsonify(accounts.roster_overview())

    @app.post("/api/admin/roster")
    @guards.admin_required
    def roster_add():
        data = body()
        entry = accounts.roster_add(g.user, data.get("employee_id"), data.get("first_name"), data.get("middle_initial"),
                                    data.get("last_name"), data.get("building"), data.get("position"), data.get("email"))
        return jsonify(entry), 201

    @app.put("/api/admin/roster/<employee_id>")
    @guards.admin_required
    def roster_update(employee_id):
        data = body()
        return jsonify(accounts.roster_update(g.user, employee_id, data.get("first_name"), data.get("middle_initial"),
                                              data.get("last_name"), data.get("building"), data.get("position"), data.get("email")))

    @app.post("/api/admin/roster/cmdi")
    @guards.admin_required
    def roster_cmdi():
        """Add the CMDI faculty and staff list (database/cmdi_faculty.csv). People who are already in the roster are skipped."""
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
