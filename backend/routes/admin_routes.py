"""Administrator routes. Only the administrator may use them.

  staff accounts         add IT staff, set an email, switch an account on or off, reset a password
  requests for accounts  the number waiting, and Approve or Reject
  faculty roster         the list of people who may ask for an account
  email                  is Gmail set up, and a test message
  audit trail            the list, and the CSV or PDF export
  tools                  sample tickets, the speed test, clean up, reset
"""
from flask import g, jsonify, request

from ..errors import ServiceError
from ..services import emails
from ..services.accounts.email_check import clean_email
from ..services.audit_trail import EXPORT_HEADERS
from ..settings import cmdi_roster_path, use_https
from .helpers import export_response, int_arg, json_body

AUDIT_PDF_WEIGHTS = [2.2, 1.6, 1.2, 2.4, 6]


def register_admin_routes(app, tickets, accounts, audit, mailer, guards):
    """Connect every administrator route. Each group of routes is in its own function below."""
    _staff_routes(app, accounts, guards)
    _account_request_routes(app, accounts, mailer, guards)
    _roster_routes(app, accounts, guards)
    _mail_routes(app, mailer, guards)
    _audit_routes(app, audit, guards)
    _tools_routes(app, tickets, guards)


# ---- staff accounts ----------------------------------------------------------
def _staff_routes(app, accounts, guards):
    @app.get("/api/admin/staff")
    @guards.admin_required
    def list_staff():
        return jsonify(accounts.list_staff_accounts())

    @app.post("/api/admin/staff")
    @guards.admin_required
    def create_staff():
        data = json_body()
        user = accounts.create_staff(g.user, data.get("first_name"), data.get("last_name"), data.get("username"),
                                     data.get("password"), data.get("confirm"), data.get("email"))
        return jsonify({"user": user}), 201

    @app.post("/api/admin/accounts/<key>/email")
    @guards.admin_required
    def set_email(key):
        return jsonify({"user": accounts.set_email(g.user, key, json_body().get("email"))})

    @app.post("/api/admin/accounts/<key>/active")
    @guards.admin_required
    def set_active(key):
        return jsonify({"user": accounts.set_active(g.user, key, bool(json_body().get("active")))})

    @app.post("/api/admin/accounts/<key>/password")
    @guards.admin_required
    def reset_password(key):
        data = json_body()
        return jsonify({"user": accounts.reset_password(g.user, key, data.get("password"), data.get("confirm"))})


# ---- requests for an account (Create account) --------------------------------
def _login_address():
    """The address people open to log in. It goes into the 'approved' email."""
    base = f"https://{request.host}" if use_https() else request.host_url.rstrip("/")
    return f"{base}/login"


def _tell(mailer, user, message):
    """Email the person about the decision. A problem with the email must not undo the decision."""
    if not user["email"]:
        return {"emailed": False, "email_problem": "This person has no email address."}
    try:
        subject, text, html = message
        mailer.send(user["email"], subject, text, html)
        return {"emailed": True}
    except ServiceError as problem:
        return {"emailed": False, "email_problem": problem.message}


def _account_request_routes(app, accounts, mailer, guards):
    @app.get("/api/admin/pending-count")
    @guards.admin_required
    def pending_count():
        return jsonify({"count": accounts.pending_count()})

    @app.post("/api/admin/accounts/<key>/approve")
    @guards.admin_required
    def approve_account(key):
        user = accounts.approve(g.user, key)
        message = emails.approved(user["full_name"], user["username"], _login_address())
        return jsonify({"user": user, **_tell(mailer, user, message)})

    @app.post("/api/admin/accounts/<key>/reject")
    @guards.admin_required
    def reject_account(key):
        user = accounts.reject(g.user, key)
        return jsonify({"user": user, **_tell(mailer, user, emails.rejected(user["full_name"]))})


# ---- faculty roster ----------------------------------------------------------
def _roster_routes(app, accounts, guards):
    @app.get("/api/admin/roster")
    @guards.admin_required
    def roster():
        return jsonify(accounts.roster_overview())

    @app.post("/api/admin/roster")
    @guards.admin_required
    def roster_add():
        data = json_body()
        entry = accounts.roster_add(g.user, data.get("employee_id"), data.get("first_name"), data.get("last_name"),
                                    data.get("building"), data.get("position"), data.get("email"))
        return jsonify(entry), 201

    @app.put("/api/admin/roster/<employee_id>")
    @guards.admin_required
    def roster_update(employee_id):
        data = json_body()
        return jsonify(accounts.roster_update(g.user, employee_id, data.get("first_name"), data.get("last_name"),
                                              data.get("building"), data.get("position"), data.get("email")))

    @app.post("/api/admin/roster/cmdi")
    @guards.admin_required
    def roster_cmdi():
        """Add the CMDI faculty and staff list (database/cmdi_faculty.csv). People who are already in the roster are skipped."""
        with open(cmdi_roster_path(), encoding="utf-8") as handle:
            return jsonify(accounts.roster_import(g.user, handle.read()))

    @app.post("/api/admin/roster/import")
    @guards.admin_required
    def roster_import():
        return jsonify(accounts.roster_import(g.user, json_body().get("csv")))

    @app.delete("/api/admin/roster/<employee_id>")
    @guards.admin_required
    def roster_remove(employee_id):
        return jsonify(accounts.roster_remove(g.user, employee_id))


# ---- email (Gmail) -----------------------------------------------------------
def _mail_routes(app, mailer, guards):
    @app.get("/api/admin/mail")
    @guards.admin_required
    def mail_status():
        return jsonify(mailer.status())

    @app.post("/api/admin/mail/test")
    @guards.admin_required
    def mail_test():
        """Send a test message to the administrator's own email, to see that Gmail works."""
        to = clean_email(json_body().get("email") or g.user.get("email"))
        mailer.send(to, "Helpdesk test email", "This is a test. If you can read this, Helpdesk can send emails.\n")
        return jsonify({"message": f"A test email was sent to {to}."})


# ---- audit trail -------------------------------------------------------------
def _audit_routes(app, audit, guards):
    def category():
        value = request.args.get("category", "all")
        return None if value == "all" else value

    @app.get("/api/admin/audit")
    @guards.admin_required
    def audit_page():
        return jsonify(audit.page(category(), int_arg("page", 1)))

    @app.get("/api/admin/audit/export")
    @guards.admin_required
    def audit_export():
        return export_response("Helpdesk audit trail", "events", audit.export_rows(category()), EXPORT_HEADERS,
                               AUDIT_PDF_WEIGHTS, "helpdesk_audit_trail", g.user["full_name"])


# ---- tools -------------------------------------------------------------------
def _tools_routes(app, tickets, guards):
    @app.get("/api/admin/inside")
    @guards.admin_required
    def inside():
        return jsonify(tickets.inside())

    @app.post("/api/admin/seed")
    @guards.admin_required
    def seed():
        return jsonify(tickets.seed(g.user, json_body().get("count", 1000))), 201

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
