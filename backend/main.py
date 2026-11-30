"""Start here to run the program on your own computer: python -m backend.main

It opens the database, loads the tickets, accounts and roster into memory (the heap and the hash tables),
starts the web server and opens the browser.
"""
import os
import threading
import webbrowser

from database.account_database import AccountDatabase
from database.audit_database import AuditDatabase
from database.connection import init_schema
from database.note_database import NoteDatabase
from database.roster_database import RosterDatabase
from database.ticket_database import TicketDatabase

from .routes import create_app
from .services.tickets.buildings import ensure_building_file
from .services.mailer import ensure_mail_file
from .services.accounts.service import AccountService
from .services.audit_trail import AuditTrail
from .services.picture_store import PictureStore
from .services.accounts.roster import RosterService
from .services.tickets.service import TicketService
from .settings import HOST, PASSWORD_ITERATIONS, PORT, default_db_path


def build_services(db_path, iterations=PASSWORD_ITERATIONS):
    """Create the database tables and the services, and load the saved data into memory.

    Pictures are kept in an "uploads" folder next to the database file.
    """
    init_schema(db_path)
    pictures = PictureStore(os.path.join(os.path.dirname(db_path), "uploads"))
    audit = AuditTrail(AuditDatabase(db_path))
    roster = RosterService(RosterDatabase(db_path))
    accounts = AccountService(AccountDatabase(db_path), audit, roster, pictures, iterations)
    buildings_file = os.path.join(os.path.dirname(db_path), "buildings.txt")
    ensure_building_file(buildings_file)
    ensure_mail_file(os.path.join(os.path.dirname(db_path), "mail_settings.txt"))
    tickets = TicketService(TicketDatabase(db_path), audit, NoteDatabase(db_path), pictures, buildings_file)
    audit.load()
    roster.load()
    accounts.load()
    tickets.load()
    return tickets, accounts, audit


def main():
    """Start the program on this computer: build the services, open the browser and run the web server."""
    tickets, accounts, audit = build_services(default_db_path())
    app = create_app(tickets, accounts, audit, accounts.secret_key())
    url = f"http://{HOST}:{PORT}"
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    print(f"Helpdesk Ticket System is running at {url}")
    print("Close this window to stop it.")
    app.run(host=HOST, port=PORT, debug=False)


if __name__ == "__main__":
    main()
