"""Ticket routes. Reading and sending tickets is open to every logged-in account. Handling tickets is for staff.

  reading         the lists, one ticket, search, and what the dashboard, the bell and the exports show
  sending         a new ticket and its picture (any logged-in account)
  handling        process the next ticket, resolve, reopen, hand over, change priority, notes, Undo and Redo (staff only)
"""
from flask import g, jsonify, request

from ..services.tickets.queries import EXPORT_HEADERS
from ..settings import FEED_PAGE_SIZE, PAGE_SIZE
from .helpers import export_response, int_arg, json_body, picture_response, uploaded_bytes

TICKET_PDF_WEIGHTS = [1, 4.2, 2, 1.4, 2.4, 1.2, 1.4, 2.2, 2.2, 2.2]


def register_ticket_routes(app, tickets, audit, guards):
    """Connect every ticket route. Each group of routes is in its own function below."""
    _ticket_reading_routes(app, tickets, guards)
    _dashboard_routes(app, tickets, audit, guards)
    _sending_routes(app, tickets, guards)
    _handling_routes(app, tickets, guards)


# ---- reading tickets ---------------------------------------------------------
def _ticket_reading_routes(app, tickets, guards):
    @app.get("/api/tickets")
    @guards.login_required
    def list_tickets():
        return jsonify(tickets.page(g.user, request.args.get("status", "waiting"), int_arg("page", 1), PAGE_SIZE,
                                    int_arg("priority", 0) or None, request.args.get("building") or None))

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



# ---- what the dashboard, the bell and the exports show -----------------------
def _dashboard_routes(app, tickets, audit, guards):
    @app.get("/api/summary")
    @guards.login_required
    def summary():
        return jsonify(tickets.summary(g.user))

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
        before = int_arg("before_id", 0) or None
        return jsonify(audit.feed(before, int_arg("limit", FEED_PAGE_SIZE)))

    @app.get("/api/notifications")
    @guards.login_required
    def notifications():
        return jsonify(tickets.notifications(g.user))

    @app.get("/api/export")
    @guards.staff_required
    def export():
        return export_response("Helpdesk tickets", "tickets", tickets.export_rows(), EXPORT_HEADERS,
                               TICKET_PDF_WEIGHTS, "helpdesk_tickets", g.user["full_name"])


# ---- sending (any logged-in account) -----------------------------------------
def _sending_routes(app, tickets, guards):
    @app.post("/api/tickets")
    @guards.login_required
    def add_ticket():
        data = json_body()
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


# ---- handling (staff only) ---------------------------------------------------
def _handling_routes(app, tickets, guards):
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
        return jsonify(tickets.change_priority(g.user, ticket_id, json_body().get("priority")))

    @app.post("/api/tickets/<ticket_id>/notes")
    @guards.staff_required
    def add_note(ticket_id):
        return jsonify(tickets.add_note(g.user, ticket_id, json_body().get("text"))), 201

    @app.post("/api/undo")
    @guards.staff_required
    def undo():
        return jsonify(tickets.undo(g.user))

    @app.post("/api/redo")
    @guards.staff_required
    def redo():
        return jsonify(tickets.redo(g.user))
