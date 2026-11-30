"""The tickets in memory: the heap of waiting tickets and the hash table of every ticket.

This is the one place that touches both data structures, and it keeps them in step with the database.

  HashTable   ticket ID -> ticket. Finding a ticket by its ID is O(1) on average.
  MinHeap     only the Waiting tickets. The root is always the ticket to serve next (the most urgent, then the oldest).

The database is the permanent copy. The memory is rebuilt from it every time the program starts (load).
The other service files (actions, undo and redo, reading) only call the methods of this class.
"""
import threading

from ...data_structures import HashTable, MinHeap
from ...errors import NotFoundError
from ...settings import PRIORITY_NAMES, STATUS_WAITING
from .rules import minutes_since, normalize_ticket_id, stamp, visible_to


class TicketStore:
    """The tickets in memory (the hash table and the heap), kept in step with the database."""
    def __init__(self, database, notes, pictures):
        self.db = database
        self.notes = notes
        self.pictures = pictures
        self.lock = threading.RLock()        # one person at a time changes the tickets
        self.clear_memory()

    # ---------------------------------------------------------------- memory
    def clear_memory(self):
        self.tickets = HashTable()
        self.waiting = MinHeap()
        self._next_seq = 1                   # the next ticket number is T-(1000 + seq)

    def load(self):
        """Read the database and rebuild the heap and the hash table."""
        with self.lock:
            self.clear_memory()
            for ticket in self.db.load_tickets():
                self.register(ticket)
                self._next_seq = max(self._next_seq, ticket["seq"] + 1)

    def register(self, ticket):
        """Put a ticket in memory: always in the hash table, and also in the heap if it is waiting."""
        self.tickets.put(ticket["id"], ticket)
        if ticket["status"] == STATUS_WAITING:
            self.waiting.insert(ticket["priority"], ticket["seq"], ticket["id"])

    # ---------------------------------------------------------------- creating and removing
    def new_ticket(self, issue, reporter, building, room, priority, created_by="", created_at=None, is_sample=False):
        """Make a ticket (not saved yet). It takes the next number."""
        seq = self._next_seq
        self._next_seq += 1
        moment = created_at or stamp()
        return {
            "id": f"T-{1000 + seq}", "seq": seq, "issue": issue, "reporter": reporter,
            "building": building, "room": room, "priority": priority, "status": STATUS_WAITING,
            "created_at": moment, "updated_at": moment, "created_by": created_by, "handled_by": "", "picture": "",
            "is_sample": 1 if is_sample else 0,
        }

    def add(self, ticket):
        """Save one new ticket in the database and in memory."""
        self.db.insert_ticket(ticket)
        self.register(ticket)
        self._next_seq = max(self._next_seq, ticket["seq"] + 1)

    def add_many(self, tickets):
        self.db.insert_many(tickets)
        for ticket in tickets:
            self.register(ticket)

    def forget(self, ticket):
        """Remove a ticket completely (used when the creation of a ticket is undone)."""
        self.waiting.remove(ticket["id"])
        self.tickets.remove(ticket["id"])
        self.db.delete_ticket(ticket["id"])
        self.notes.delete_for_ticket(ticket["id"])
        self.pictures.delete("tickets", ticket["picture"])
        # Give the number back if it was the newest one, so the next ticket takes its place (T-1003 again, not T-1004).
        if ticket["seq"] == self._next_seq - 1:
            self._next_seq -= 1

    def wipe(self):
        """Delete every ticket, note and picture (Tools > Reset all tickets)."""
        self.db.clear()
        self.notes.clear()
        self.pictures.clear("tickets")
        self.clear_memory()

    # ---------------------------------------------------------------- changing
    def change(self, ticket, **fields):
        """The one place that changes a ticket. It keeps the heap and the database in step."""
        if ticket["status"] == STATUS_WAITING:
            self.waiting.remove(ticket["id"])                # leave the heap first ...
        ticket.update(fields)
        if ticket["status"] == STATUS_WAITING:
            self.waiting.insert(ticket["priority"], ticket["seq"], ticket["id"])    # ... and come back if still waiting
        self.save_state(ticket)

    def save_state(self, ticket):
        self.db.update_state(ticket["id"], ticket["status"], ticket["updated_at"], ticket["handled_by"], ticket["priority"])

    def take_next_waiting(self):
        """Take the ticket to serve next out of the heap (extract-min). None if nobody is waiting.

        The ticket is no longer in the heap afterwards, so the caller changes its state and calls save_state.
        """
        top = self.waiting.extract_min()
        return None if top is None else self.tickets.get(top[2])

    @staticmethod
    def snapshot(ticket):
        """What Undo needs to put the ticket back the way it was."""
        return {k: ticket[k] for k in ("status", "handled_by", "updated_at", "priority")}

    # ---------------------------------------------------------------- reading one ticket
    def require(self, actor, ticket_id):
        """The ticket, or a NotFoundError. A faculty member gets the same error for a ticket that is not theirs."""
        key = normalize_ticket_id(ticket_id)
        ticket = self.tickets.get(key)
        if ticket is None or not visible_to(actor, ticket):
            raise NotFoundError(f"No ticket with ID {key}. Check the ID and try again.")
        return ticket

    def present(self, ticket, position=None):
        """A copy of the ticket that is safe to send to the browser."""
        out = dict(ticket)
        out["picture_version"] = out.pop("picture")           # the file name also tells the browser when the picture changed
        out["has_picture"] = bool(out["picture_version"])
        out["priority_label"] = PRIORITY_NAMES[ticket["priority"]]
        if ticket["status"] == STATUS_WAITING:
            out["waited_minutes"] = minutes_since(ticket["created_at"])
            out["queue_position"] = position if position is not None else self.waiting.rank_of(ticket["priority"], ticket["seq"])
        return out
