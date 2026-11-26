"""Ticket routes. Reading and sending tickets is open to every logged-in account. Handling tickets is for staff."""
from datetime import datetime

from flask import Response, g, jsonify, request, send_file

from ..services.audit_trail import AuditTrail
from ..services.tickets.queries import EXPORT_HEADERS
from ..settings import FEED_PAGE_SIZE, PAGE_SIZE, UPLOAD_MAX_BYTES
from ..tools.reports import rows_to_csv, rows_to_pdf

PDF_WEIGHTS = [1, 4.2, 2, 1.4, 2.4, 1.2, 1.4, 2.2, 2.2, 2.2]


def register_ticket_routes(app, tickets, audit: AuditTrail, guards):
    def body():
        return request.get_json(silent=True) or {}

    def number(name, default):
        try:
            return int(request.args.get(name, default))
        except (TypeError, ValueError):
            return default

    def uploaded_bytes():
        file = request.files.get("file")
        return file.read(UPLOAD_MAX_BYTES + 1) if file else b""

    def picture_response(path, mimetype):
        response = send_file(path, mimetype=mimetype)
        response.headers["Cache-Control"] = "private, max-age=86400"      # the ?v= in the address changes with the picture
        return response

    # ---- reading ---------------------------------------------------------
    @app.get("/api/summary")
    @guards.login_required
    def summary():
        return jsonify(tickets.summary(g.user))

    @app.get("/api/tickets")
    @guards.login_required
    def list_tickets():
        return jsonify(tickets.page(g.user, request.args.get("status", "waiting"), number("page", 1), PAGE_SIZE,
                                    number("priority", 0) or None, request.args.get("building") or None))

    @app.get("/api/tickets/<ticket_id>")
    @guards.login_required
    def get_ticket(ticket_id):
        return jsonify(tickets.find(g.user, ticket_id))

    @app.get("/api/tickets/<ticket_id>/picture")
    @guards.login_required
    def get_picture(ticket_id):
        return picture_response(*tickets.picture_file(g.user, ticket_id))

    @app.get("/api/search")
    @guards.login_required
    def search():
        return jsonify(tickets.search(g.user, request.args.get("q", "")))

    @app.get("/api/pulse")
    @guards.login_required
    def pulse():
        """A very small answer: the page asks often, and only reloads everything when this number has changed."""
        return jsonify({"version": audit.version})

    @app.get("/api/building-presets")
    @guards.login_required
    def building_presets():
        return jsonify({"buildings": tickets.preset_buildings()})

    @app.get("/api/buildings")
    @guards.staff_required
    def buildings():
        return jsonify(tickets.buildings(g.user))

    @app.get("/api/hourly")
    @guards.staff_required
    def hourly():
        return jsonify(tickets.hourly_today())

    @app.get("/api/activity")
    @guards.staff_required
    def activity():
        before = number("before_id", 0) or None
        return jsonify(audit.feed(before, number("limit", FEED_PAGE_SIZE)))

    @app.get("/api/notifications")
    @guards.login_required
    def notifications():
        return jsonify(tickets.notifications(g.user))

    @app.get("/api/export")
    @guards.staff_required
    def export():
        rows = tickets.export_rows()
        if request.args.get("format") == "pdf":
            subtitle = f"{len(rows)} tickets. Exported by {g.user['full_name']} on {datetime.now():%Y-%m-%d %H:%M}."
            data = rows_to_pdf("Helpdesk tickets", subtitle, EXPORT_HEADERS, rows, PDF_WEIGHTS)
            return Response(data, mimetype="application/pdf",
                            headers={"Content-Disposition": "attachment; filename=helpdesk_tickets.pdf"})
        return Response(rows_to_csv(EXPORT_HEADERS, rows), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=helpdesk_tickets.csv"})

    # ---- actions ---------------------------------------------------------
    @app.post("/api/tickets")
    @guards.login_required
    def add_ticket():
        data = body()
        ticket = tickets.add_ticket(g.user, data.get("issue"), data.get("reporter"), data.get("building"),
                                    data.get("room"), data.get("priority"))
        return jsonify(ticket), 201

    @app.post("/api/tickets/<ticket_id>/picture")
    @guards.login_required
    def set_picture(ticket_id):
        return jsonify(tickets.set_picture(g.user, ticket_id, uploaded_bytes()))

    @app.delete("/api/tickets/<ticket_id>/picture")
    @guards.login_required
    def remove_picture(ticket_id):
        return jsonify(tickets.remove_picture(g.user, ticket_id))

    @app.post("/api/process-next")
    @guards.staff_required
    def process_next():
        return jsonify(tickets.process_next(g.user))

    @app.post("/api/tickets/<ticket_id>/resolve")
    @guards.staff_required
    def resolve(ticket_id):
        return jsonify(tickets.resolve(g.user, ticket_id))

    @app.post("/api/tickets/<ticket_id>/reopen")
    @guards.staff_required
    def reopen(ticket_id):
        return jsonify(tickets.reopen(g.user, ticket_id))

    @app.post("/api/tickets/<ticket_id>/assign")
    @guards.staff_required
    def assign(ticket_id):
        return jsonify(tickets.assign(g.user, ticket_id))

    @app.post("/api/tickets/<ticket_id>/priority")
    @guards.staff_required
    def change_priority(ticket_id):
        return jsonify(tickets.change_priority(g.user, ticket_id, body().get("priority")))

    @app.post("/api/tickets/<ticket_id>/notes")
    @guards.staff_required
    def add_note(ticket_id):
        return jsonify(tickets.add_note(g.user, ticket_id, body().get("text"))), 201

    @app.post("/api/undo")
    @guards.staff_required
    def undo():
        return jsonify(tickets.undo(g.user))

    @app.post("/api/redo")
    @guards.staff_required
    def redo():
        return jsonify(tickets.redo(g.user))
