"""Audit trail: a record of who did what, and when.

Two categories:
  "account"  logins, logouts, new accounts, password and photo changes
  "ticket"   adding, processing, resolving, reopening, undoing, notes and pictures

The newest "ticket" entries are also kept in a doubly linked list. It answers the first page of the
Recent activity box quickly. Older pages come from the database, so the box can scroll back to the very start.
"""
import re
import threading
from datetime import datetime

from ..data_structures import DoublyLinkedList
from ..settings import ACTIVITY_LIMIT, AUDIT_PAGE_SIZE, EXPORT_MAX_ROWS, FEED_PAGE_SIZE

CATEGORY_ACCOUNT = "account"
CATEGORY_TICKET = "ticket"
CATEGORIES = (CATEGORY_ACCOUNT, CATEGORY_TICKET)

EXPORT_HEADERS = ["Time", "User", "Type", "Action", "Details"]


class AuditTrail:
    """Records events, reads them back, and keeps the newest ones in a doubly linked list."""
    def __init__(self, database):
        self._db = database
        self._recent = DoublyLinkedList()    # newest ticket events first
        self._lock = threading.RLock()
        self._version = 0                    # goes up by one with every recorded event; the page checks it to know when to reload

    @property
    def version(self):
        return self._version

    def load(self):
        """Fill the linked list with the ticket events saved in the database."""
        with self._lock:
            self._recent.clear()
            for entry in self._db.load_recent(CATEGORY_TICKET, ACTIVITY_LIMIT):
                self._recent.push_front(entry)

    def record(self, username, category, action, details=""):
        """Save one event (who, which kind, what and the details) in the database and in the linked list."""
        entry = {
            "time": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
            "username": username,
            "category": category,
            "action": action,
            "details": details,
        }
        with self._lock:
            entry["id"] = self._db.insert(entry)
            self._version += 1
            if category == CATEGORY_TICKET:
                self._recent.push_front(entry)
                if len(self._recent) > ACTIVITY_LIMIT:
                    self._recent.pop_back()
            return entry

    def for_ticket(self, ticket_id, limit=30):
        """The ticket events that mention one ticket, newest first. This is the History box in the ticket details.

        A handover is recorded as an event, so it shows up here: who handed the ticket over, and to whom.
        """
        exact = re.compile(rf"(?<![\w-]){re.escape(ticket_id)}(?!\d)")      # T-1001 must not match T-10010
        with self._lock:
            rows = self._db.search(CATEGORY_TICKET, ticket_id, 300)
        return [row for row in rows if exact.search(row["details"])][:limit]

    def feed(self, before_id=None, limit=FEED_PAGE_SIZE):
        """Ticket events, newest first. Pass the id of the oldest event you already have to get the next ones."""
        limit = max(1, min(int(limit), 100))
        with self._lock:
            if before_id is None:
                items = self._recent.items(limit)                 # fast path: the linked list
                has_more = self._db.count(CATEGORY_TICKET) > len(items)
            else:
                rows = self._db.feed(CATEGORY_TICKET, int(before_id), limit + 1)
                items, has_more = rows[:limit], len(rows) > limit
            return {"items": items, "has_more": has_more}

    def page(self, category=None, page_number=1, size=AUDIT_PAGE_SIZE):
        """One page of the full record. category=None means everything."""
        if category not in (None, *CATEGORIES):
            category = None
        with self._lock:
            total = self._db.count(category)
            pages = max(1, -(-total // size))
            page_number = min(max(1, page_number), pages)
            items = self._db.page(category, size, (page_number - 1) * size)
            return {"items": items, "page": page_number, "pages": pages, "total": total}

    def export_rows(self, category=None):
        """Every event (newest first) as rows of text, for the CSV and PDF export."""
        if category not in (None, *CATEGORIES):
            category = None
        with self._lock:
            entries = self._db.page(category, EXPORT_MAX_ROWS, 0)
        return [[e["time"].replace("T", " "), e["username"], e["category"].title(), e["action"], e["details"]]
                for e in entries]

    def clear_tickets(self):
        with self._lock:
            self._db.delete_category(CATEGORY_TICKET)
            self._recent.clear()
