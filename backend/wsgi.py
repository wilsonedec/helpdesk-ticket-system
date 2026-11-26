"""Entry point for a web host (PythonAnywhere). The host imports `application` from this file.

It builds the same services as backend/main.py, but it does not start a server or open a browser:
the host runs the app. Set HELPDESK_DATA_DIR and HELPDESK_HTTPS first (see pythonanywhere_wsgi.py).
"""
import os

from .settings import apply_timezone

# The host's clock is UTC. Use the school's clock instead, so ticket times and "tickets today by hour" are correct.
os.environ.setdefault("HELPDESK_TIMEZONE", "Asia/Manila")
apply_timezone()

from .main import build_services
from .routes import create_app
from .settings import default_db_path

tickets, accounts, audit = build_services(default_db_path())
application = create_app(tickets, accounts, audit, accounts.secret_key())
