"""Web routes. create_app() builds the Flask app and connects the route files to the services."""
import os

from flask import Flask, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge

from ..errors import ServiceError
from ..services.mailer import Mailer
from ..services.accounts.recovery import RecoveryService
from ..settings import REQUEST_MAX_BYTES, frontend_dir, mail_settings_path, use_https
from .admin_routes import register_admin_routes
from .auth_routes import register_auth_routes
from .guards import Guards
from .pages import register_page_routes
from .ticket_routes import register_ticket_routes


def create_app(tickets, accounts, audit, secret_key, mailer=None):
    """Build the web app. `mailer` sends the emails; the tests give it a fake one."""
    app = Flask(
        __name__,
        template_folder=os.path.join(frontend_dir(), "pages"),
        static_folder=frontend_dir(),
        static_url_path="/static",
    )
    app.secret_key = secret_key
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", MAX_CONTENT_LENGTH=REQUEST_MAX_BYTES,
                      SESSION_COOKIE_SECURE=use_https())
    _add_safety_rules(app)

    guards = Guards(accounts)
    mailer = mailer or Mailer(mail_settings_path())
    recovery = RecoveryService(accounts, mailer)
    register_page_routes(app, accounts, guards)
    register_auth_routes(app, accounts, recovery, guards)
    register_ticket_routes(app, tickets, audit, guards)
    register_admin_routes(app, tickets, accounts, audit, mailer, guards)
    return app


def _add_safety_rules(app):
    """The rules that apply to every request: a check header, no caching, and one way to report an error."""

    @app.before_request
    def require_fetch_header():
        """Every change (POST) must come from our own page. A form on another site cannot add this header."""
        if request.path.startswith("/api/") and request.method not in ("GET", "HEAD", "OPTIONS"):
            if request.headers.get("X-Requested-With") != "fetch":
                return jsonify({"error": "Request not allowed."}), 403
        return None

    @app.after_request
    def do_not_cache(response):
        """Pages and data are never cached, so the Back button cannot show the app after logging out."""
        if request.path.startswith("/api/") or response.mimetype == "text/html":
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.errorhandler(ServiceError)
    def handle_service_error(error):
        return jsonify({"error": error.message}), error.status

    @app.errorhandler(RequestEntityTooLarge)
    def handle_too_large(error):
        return jsonify({"error": "That file is too big. Use a picture up to 2 MB."}), 413
