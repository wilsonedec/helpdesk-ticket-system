"""All ticket rules start here. The web routes call this class and nothing else.

The work is split into small files, so each one can be explained on its own:

  tickets/rules.py      stateless helpers: IDs, times, pages, and the checks on what a person typed
  tickets/store.py      the tickets in memory: the MinHeap (waiting line) and the HashTable (find by ID)
  tickets/history.py    Undo and Redo (two Stacks)
  tickets/queries.py    reading: lists, search (KMP), numbers for the dashboard, notifications, the chart
  tickets/service.py    this file: the actions (add, process, hand over, resolve ...), notes, pictures,
                       and the administrator tools. It also hands the reading methods on to ticket_queries.

An action always goes in the same order:  check the person's input  ->  change the ticket (store)  ->
remember it for Undo (history)  ->  write it in the audit trail.
The Recent activity list (a doubly linked list) lives in audit_trail.py.
"""
from datetime import datetime

from ...errors import ConflictError, NotFoundError, ValidationError
from ...settings import (
    MAX_NOTE_LENGTH,
    MAX_SEED,
    PAGE_SIZE,
    PRIORITY_NAMES,
    STATUS_IN_PROGRESS,
    STATUS_RESOLVED,
    STATUS_WAITING,
)
from ...tools import performance_test, sample_data
from ..audit_trail import CATEGORY_TICKET
from .history import ActionHistory
from .queries import TicketQueries
from .rules import clean_new_ticket, is_staff, parse_priority, short, stamp
from .store import TicketStore


class TicketService:
    """Every action on tickets, with its rules. The routes call only this class for tickets."""
    def __init__(self, database, audit, notes, pictures, buildings_file=None):
        self._audit = audit
        self._notes = notes
        self._pictures = pictures
        self.store = TicketStore(database, notes, pictures)
        self._lock = self.store.lock
        self._history = ActionHistory(self.store, audit)
        self._queries = TicketQueries(self.store, self._history, audit, buildings_file)

    def load(self):
        """Read the database and rebuild the heap and the hash table. Called when the program starts."""
        with self._lock:
            self.store.load()
            self._history.clear()

    def _log(self, actor, action, ticket, text=None):
        """Write one line in the audit trail, like:  T-1042 (Urgent): No internet in the lab"""
        label = PRIORITY_NAMES[ticket["priority"]]
        self._audit.record(actor["username"], CATEGORY_TICKET, action, f"{ticket['id']} ({label}): {text or short(ticket['issue'])}")

    # ==================================================================
    # Actions on tickets
    # ==================================================================
    def add_ticket(self, actor, issue, reporter, building, room, priority):
        """Send a new ticket. Faculty always report for themselves, from the building of their account."""
        if not is_staff(actor):
            reporter = actor["full_name"]                       # faculty always report for themselves ...
            building = actor.get("building") or building         # ... from the building in their account
        issue, reporter, building, room, priority = clean_new_ticket(issue, reporter, building, room, priority)
        with self._lock:
            ticket = self.store.new_ticket(issue, reporter, building, room, priority, created_by=actor["key"])
            self.store.add(ticket)
            self._history.remember(actor, "add", ticket, f"Added {ticket['id']}")
            self._log(actor, "Added ticket", ticket)
            return self.store.present(ticket)

    def process_next(self, actor):
        """Take the most urgent waiting ticket (the oldest one among equals). This is the heap's extract-min."""
        with self._lock:
            ticket = self.store.take_next_waiting()
            if ticket is None:
                raise NotFoundError("No tickets are waiting.")
            before = self.store.snapshot(ticket)
            # The heap already gave the ticket up, so only its state changes here.
            ticket.update(status=STATUS_IN_PROGRESS, handled_by=actor["full_name"], updated_at=stamp())
            self.store.save_state(ticket)
            self._history.remember(actor, "process", ticket, f"Processed {ticket['id']}", before)
            self._log(actor, "Processing ticket", ticket)
            return self.store.present(ticket)

    def assign(self, actor, ticket_id):
        """Give a ticket to yourself, without changing its place in line.

        If another IT staff member was handling it, this is a handover (for example in an emergency).
        The audit trail records who it came from and who took it, and the ticket's History box shows it.
        """
        with self._lock:
            ticket = self.store.require(actor, ticket_id)
            if ticket["status"] == STATUS_RESOLVED:
                raise ConflictError("A resolved ticket cannot be assigned.")
            previous = ticket["handled_by"]
            if previous == actor["full_name"]:
                raise ConflictError(f"{ticket['id']} is already assigned to you.")
            before = self.store.snapshot(ticket)
            self.store.change(ticket, handled_by=actor["full_name"], updated_at=stamp())
            self._history.remember(actor, "assign", ticket, f"Assigned {ticket['id']}", before)
            if previous:
                self._log(actor, "Handed over ticket", ticket, f"handed over from {previous} to {actor['full_name']}")
            else:
                self._log(actor, "Assigned ticket", ticket)
            return self.store.present(ticket)

    def resolve(self, actor, ticket_id):
        """Mark a ticket as resolved."""
        with self._lock:
            ticket = self.store.require(actor, ticket_id)
            if ticket["status"] == STATUS_RESOLVED:
                raise ConflictError(f"{ticket['id']} is already resolved.")
            before = self.store.snapshot(ticket)
            self.store.change(ticket, status=STATUS_RESOLVED, updated_at=stamp(),
                              handled_by=ticket["handled_by"] or actor["full_name"])
            self._history.remember(actor, "resolve", ticket, f"Resolved {ticket['id']}", before)
            self._log(actor, "Resolved ticket", ticket)
            return self.store.present(ticket)

    def reopen(self, actor, ticket_id):
        """Put a resolved ticket back in line."""
        with self._lock:
            ticket = self.store.require(actor, ticket_id)
            if ticket["status"] != STATUS_RESOLVED:
                raise ConflictError("Only resolved tickets can be reopened.")
            before = self.store.snapshot(ticket)
            self.store.change(ticket, status=STATUS_WAITING, handled_by="", updated_at=stamp())
            self._history.remember(actor, "reopen", ticket, f"Reopened {ticket['id']}", before)
            self._log(actor, "Reopened ticket", ticket)
            return self.store.present(ticket)

    def change_priority(self, actor, ticket_id, priority):
        """Move a waiting ticket up or down the line by changing its priority."""
        priority = parse_priority(priority)
        with self._lock:
            ticket = self.store.require(actor, ticket_id)
            if ticket["status"] != STATUS_WAITING:
                raise ConflictError("Only waiting tickets can change priority.")
            if ticket["priority"] == priority:
                raise ConflictError(f"{ticket['id']} is already {PRIORITY_NAMES[priority]}.")
            before = self.store.snapshot(ticket)
            self.store.change(ticket, priority=priority, updated_at=stamp())
            self._history.remember(actor, "priority", ticket, f"Changed priority of {ticket['id']}", before)
            self._log(actor, f"Priority set to {PRIORITY_NAMES[priority]}", ticket)
            return self.store.present(ticket)

    # ==================================================================
    # Undo and Redo
    # ==================================================================
    def undo(self, actor):
        with self._lock:
            return self._history.undo(actor)

    def redo(self, actor):
        with self._lock:
            return self._history.redo(actor)

    # ==================================================================
    # Notes (staff only) and pictures
    # ==================================================================
    def add_note(self, actor, ticket_id, text):
        """Add a note to a ticket (staff only)."""
        text = str(text or "").strip()
        if not text:
            raise ValidationError("Write a note first.")
        if len(text) > MAX_NOTE_LENGTH:
            raise ValidationError(f"Keep the note under {MAX_NOTE_LENGTH} characters.")
        with self._lock:
            ticket = self.store.require(actor, ticket_id)
            note = {"author": actor["full_name"], "text": text, "created_at": stamp()}
            note["id"] = self._notes.add(ticket["id"], note["author"], text, note["created_at"])
            self._audit.record(actor["username"], CATEGORY_TICKET, "Added note", f"{ticket['id']}: {short(text)}")
            return note

    def set_picture(self, actor, ticket_id, data):
        """Attach a picture of the problem. A ticket has one picture, so a new one replaces the old one."""
        with self._lock:
            ticket = self.store.require(actor, ticket_id)
            filename = self._pictures.save("tickets", data)
            old = ticket["picture"]
            ticket["picture"] = filename
            self.store.db.update_picture(ticket["id"], filename)
            self._pictures.delete("tickets", old)
            self._log(actor, "Replaced picture" if old else "Added picture", ticket)
            return self.store.present(ticket)

    def remove_picture(self, actor, ticket_id):
        """Remove the picture of a ticket."""
        with self._lock:
            ticket = self.store.require(actor, ticket_id)
            if not ticket["picture"]:
                raise ConflictError("This ticket has no picture.")
            self._pictures.delete("tickets", ticket["picture"])
            ticket["picture"] = ""
            self.store.db.update_picture(ticket["id"], "")
            self._log(actor, "Removed picture", ticket)
            return self.store.present(ticket)

    def picture_file(self, actor, ticket_id):
        """(path, mimetype) of a ticket's picture."""
        with self._lock:
            ticket = self.store.require(actor, ticket_id)
            path = self._pictures.path("tickets", ticket["picture"]) if ticket["picture"] else None
            if path is None:
                raise NotFoundError("This ticket has no picture.")
            return path, self._pictures.mimetype(ticket["picture"])

    # ==================================================================
    # Reading (the work is in tickets/queries.py)
    # ==================================================================
    def find(self, actor, ticket_id):
        return self._queries.find(actor, ticket_id)

    def search(self, actor, text):
        return self._queries.search(actor, text)

    def page(self, actor, tab, page_number=1, size=PAGE_SIZE, priority=None, building=None):
        return self._queries.page(actor, tab, page_number, size, priority, building)

    def buildings(self, actor):
        return self._queries.buildings(actor)

    def preset_buildings(self):
        return self._queries.preset_buildings()

    def summary(self, actor):
        return self._queries.summary(actor)

    def notifications(self, actor):
        return self._queries.notifications(actor)

    def hourly_today(self):
        return self._queries.hourly_today()

    def inside(self):
        return self._queries.inside()

    def export_rows(self):
        return self._queries.export_rows()

    # ==================================================================
    # Demo and maintenance (administrator only)
    # ==================================================================
    def seed(self, actor, count):
        """Add realistic sample tickets, spread over the past few days. They are marked, so they can be deleted alone."""
        try:
            count = int(count)
        except (TypeError, ValueError):
            count = 0
        if count < 1 or count > MAX_SEED:
            raise ValidationError(f"Choose a number from 1 to {MAX_SEED}.")
        with self._lock:
            times = sample_data.spread_times(count, datetime.now())
            tickets = [self.store.new_ticket(item["issue"], item["reporter"], item["building"], item["room"],
                                             item["priority"], created_at=stamp(moment), is_sample=True)
                       for item, moment in zip(sample_data.generate(count), times)]
            self._history.forget_redo()
            self.store.add_many(tickets)
            self._audit.record(actor["username"], CATEGORY_TICKET, "Loaded sample tickets", f"{count} tickets")
            return {"added": count}

    def remove_samples(self, actor):
        """Delete only the tickets that came from "Load sample tickets". Real tickets are kept."""
        with self._lock:
            samples = [t for t in self.store.tickets.values() if t.get("is_sample")]
            if not samples:
                raise ConflictError("There are no sample tickets to delete.")
            for ticket in samples:
                self._pictures.delete("tickets", ticket["picture"])
            removed = self.store.db.delete_samples()
            self.load()                                   # rebuild the heap and the hash table from what is left
            self._audit.record(actor["username"], CATEGORY_TICKET, "Deleted sample tickets",
                               f"{removed} sample tickets were deleted. Real tickets were kept")
            return {"removed": removed}

    def reset(self, actor):
        with self._lock:
            self.store.wipe()
            self._history.clear()
            self._audit.clear_tickets()
            self._audit.record(actor["username"], CATEGORY_TICKET, "Reset all tickets", "Every ticket was deleted")

    def cleanup(self, actor):
        """Delete picture files that no ticket uses any more, and shrink the database file."""
        with self._lock:
            used = {t["picture"] for t in self.store.tickets.values() if t["picture"]}
            removed = 0
            for name in self._pictures.names("tickets"):
                if name not in used:
                    self._pictures.delete("tickets", name)
                    removed += 1
            self.store.db.vacuum()
            self._audit.record(actor["username"], CATEGORY_TICKET, "Cleaned up the database",
                               f"{removed} unused pictures removed")
            return {"removed_pictures": removed}

    @staticmethod
    def run_benchmark():
        return performance_test.run()
