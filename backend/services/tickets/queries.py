"""Reading tickets: one ticket, search, the lists, the numbers on the dashboard, notifications and the chart.

Nothing here changes a ticket. Where each algorithm is used:

  HashTable      find a ticket by its ID (store.tickets)
  MinHeap        the Waiting list is already in order, so a page of it is read straight from the heap
  merge_sort     the In progress and Resolved lists, the oldest waiting tickets, the buildings, the export
  kmp_contains   keyword search (Knuth-Morris-Pratt)
"""
import os
from datetime import datetime

from ...algorithms import build_failure_table, kmp_contains, merge_sort
from ...data_structures import HashTable
from ...errors import ValidationError
from ...settings import (
    HOURLY_FIRST_HOUR,
    HOURLY_LAST_HOUR,
    NOTIFICATION_LIMIT,
    PAGE_SIZE,
    PRIORITY_NAMES,
    SEARCH_LIMIT,
    STATUS_IN_PROGRESS,
    STATUS_RESOLVED,
    STATUS_WAITING,
)
from .buildings import read_building_names
from .rules import ID_PATTERN, hour_label, is_staff, normalize_ticket_id, paginate, short, visible_to

STATUS_BY_TAB = {"waiting": STATUS_WAITING, "in_progress": STATUS_IN_PROGRESS, "resolved": STATUS_RESOLVED}

EXPORT_HEADERS = ["ID", "Issue", "Building", "Room", "Reported by", "Priority", "Status", "Handled by", "Created", "Updated"]


class TicketQueries:
    """Every way of reading tickets. Nothing here changes a ticket."""
    def __init__(self, store, history, audit, buildings_file=None):
        self._store = store
        self._history = history
        self._audit = audit
        self._buildings_file = buildings_file

    # ==================================================================
    # One ticket, and search
    # ==================================================================
    def find(self, actor, ticket_id):
        """One ticket. Staff also get its notes and its history (who did what, including handovers)."""
        with self._store.lock:
            ticket = self._store.require(actor, ticket_id)
            out = self._store.present(ticket)
            if is_staff(actor):
                out["notes"] = self._store.notes.list(ticket["id"])
                out["history"] = self._audit.for_ticket(ticket["id"])
            return out

    def search(self, actor, text):
        """An ID such as T-1042 uses the hash table. If no ticket has that ID, or it is a word, it is a keyword search (KMP).

        So typing 305 finds Ticket T-305 if there is one, and otherwise every ticket in Room 305.
        """
        text = str(text or "").strip()
        if not text:
            raise ValidationError("Type a ticket ID or a keyword to search.")
        with self._store.lock:
            if ID_PATTERN.match(text):
                ticket = self._store.tickets.get(normalize_ticket_id(text))
                if ticket and visible_to(actor, ticket):
                    return {"mode": "id", "query": text, "total": 1, "items": [self._store.present(ticket)]}

            pattern = text.lower()
            failure_table = build_failure_table(pattern)
            matches = []
            for ticket in self._store.tickets.values():
                if not visible_to(actor, ticket):
                    continue
                haystack = " ".join((ticket["id"], ticket["issue"], ticket["reporter"], ticket["building"], ticket["room"])).lower()
                if kmp_contains(haystack, pattern, failure_table):
                    matches.append(ticket)
            newest_first = merge_sort(matches, key=lambda t: t["seq"], descending=True)
            items = [self._store.present(t) for t in newest_first[:SEARCH_LIMIT]]
            return {"mode": "keyword", "query": text, "total": len(matches), "items": items}

    # ==================================================================
    # The lists
    # ==================================================================
    def page(self, actor, tab, page_number=1, size=PAGE_SIZE, priority=None, building=None):
        """One page of a list. `tab` is waiting, in_progress or resolved. `priority` and `building` filter it."""
        status = STATUS_BY_TAB.get(tab)
        if status is None:
            raise ValidationError("Unknown list.")
        if priority is not None and priority not in PRIORITY_NAMES:
            raise ValidationError("Unknown priority.")

        def wanted(ticket):
            return (visible_to(actor, ticket)
                    and (priority is None or ticket["priority"] == priority)
                    and (not building or ticket["building"] == building))

        store = self._store
        with store.lock:
            if status == STATUS_WAITING and is_staff(actor) and priority is None and not building:
                # Fast path: only take as many tickets out of the heap as this page needs.
                total = len(store.waiting)
                pages, page_number = paginate(total, page_number, size)
                start = (page_number - 1) * size
                ids = store.waiting.ordered_ids(limit=page_number * size)
                chosen = [(store.tickets.get(i), start + n + 1) for n, i in enumerate(ids[start:])]
            elif status == STATUS_WAITING:
                rows = []
                for position, ticket_id in enumerate(store.waiting.ordered_ids(), start=1):
                    ticket = store.tickets.get(ticket_id)
                    if wanted(ticket):
                        rows.append((ticket, position))
                total = len(rows)
                pages, page_number = paginate(total, page_number, size)
                chosen = rows[(page_number - 1) * size: page_number * size]
            else:
                rows = [t for t in store.tickets.values() if t["status"] == status and wanted(t)]
                if status == STATUS_IN_PROGRESS:
                    rows = merge_sort(rows, key=lambda t: t["seq"])
                else:
                    rows = merge_sort(rows, key=lambda t: (t["updated_at"], t["seq"]), descending=True)
                total = len(rows)
                pages, page_number = paginate(total, page_number, size)
                chosen = [(t, None) for t in rows[(page_number - 1) * size: page_number * size]]
            return {
                "tab": tab, "page": page_number, "pages": pages, "total": total, "page_size": size,
                "items": [store.present(t, position=p) for t, p in chosen],
            }

    def preset_buildings(self):
        """The buildings in buildings.txt, for the drop-down lists. Buildings that tickets already use are added too,
        so an old ticket never has a building that the list cannot show."""
        names = read_building_names(self._buildings_file) if self._buildings_file else []
        with self._store.lock:
            known = {name.lower() for name in names}
            extra = sorted({t["building"] for t in self._store.tickets.values()
                            if t["building"] and t["building"].lower() not in known}, key=str.lower)
        return names + extra

    def buildings(self, actor):
        """The buildings that have tickets, with how many tickets each one has (for the filter list)."""
        counts = HashTable()
        names = []
        with self._store.lock:
            for ticket in self._store.tickets.values():
                building = ticket["building"]
                if building and visible_to(actor, ticket):
                    if not counts.contains(building):
                        names.append(building)
                    counts.put(building, (counts.get(building) or 0) + 1)
        rows = [{"name": name, "count": counts.get(name)} for name in names]
        return merge_sort(rows, key=lambda r: r["name"].lower())

    # ==================================================================
    # The numbers on the dashboard
    # ==================================================================
    def summary(self, actor):
        """The four number cards, the banner (next in line), the longest waiting, and the Undo and Redo buttons."""
        staff = is_staff(actor)
        store = self._store
        with store.lock:
            counts = {STATUS_WAITING: 0, STATUS_IN_PROGRESS: 0, STATUS_RESOLVED: 0}
            by_priority = {"1": 0, "2": 0, "3": 0, "4": 0}
            waiting_rows = []
            for ticket in store.tickets.values():
                if not visible_to(actor, ticket):
                    continue
                counts[ticket["status"]] += 1
                if ticket["status"] == STATUS_WAITING:
                    by_priority[str(ticket["priority"])] += 1
                    waiting_rows.append(ticket)

            next_up = None
            longest = []
            if staff:
                top = store.waiting.peek()
                if top:
                    next_up = store.present(store.tickets.get(top[2]), position=1)
                oldest_first = merge_sort(waiting_rows, key=lambda t: (t["created_at"], t["seq"]))
                longest = [store.present(t) for t in oldest_first[:3]]

            result = {
                "waiting": counts[STATUS_WAITING],
                "in_progress": counts[STATUS_IN_PROGRESS],
                "resolved": counts[STATUS_RESOLVED],
                "total": sum(counts.values()),
                "waiting_by_priority": by_priority,
                "next_up": next_up,
                "longest_waiting": longest,
                "oldest_wait_minutes": longest[0]["waited_minutes"] if longest else None,
            }
            result.update(self._history.buttons_for(actor))          # can_undo, undo_label, can_redo, redo_label
            return result

    def notifications(self, actor):
        """The newest 15 things that happened (the bell). A 16th pushes out the oldest, and nothing else disappears.

        Staff: tickets sent by other people. Faculty: changes to their own tickets.
        Which of them were already opened is remembered by the browser, not here.
        """
        staff = is_staff(actor)
        found = []
        with self._store.lock:
            for t in self._store.tickets.values():
                if staff and t["created_by"] != actor["key"]:
                    found.append((t["created_at"], t["seq"], t["id"], f"New ticket {t['id']}: {short(t['issue'], 60)}"))
                elif not staff and t["created_by"] == actor["key"] and t["updated_at"] != t["created_at"]:
                    found.append((t["updated_at"], t["seq"], t["id"], f"{t['id']} is now {t['status'].lower()}."))
        newest = merge_sort(found, key=lambda x: (x[0], x[1]), descending=True)[:NOTIFICATION_LIMIT]      # the ticket number breaks a tie
        return {"items": [{"time": when, "ticket_id": ticket_id, "message": message} for when, _seq, ticket_id, message in newest]}

    def hourly_today(self):
        """How many tickets were sent in each hour of today (for the chart)."""
        now = datetime.now()
        today = now.strftime("%Y-%m-%d")
        counts = [0] * 24
        with self._store.lock:
            for ticket in self._store.tickets.values():
                if ticket["created_at"][:10] == today:
                    counts[int(ticket["created_at"][11:13])] += 1

        used = [hour for hour in range(24) if counts[hour]]
        first = min([HOURLY_FIRST_HOUR] + used)          # the chart is 7 AM to 6 PM, and grows if a ticket came earlier or later
        last = max([HOURLY_LAST_HOUR] + used)
        hours = []
        busiest = None
        best = 0
        for hour in range(first, last + 1):
            hours.append({"hour": hour, "label": hour_label(hour), "count": counts[hour], "future": hour > now.hour})
            if counts[hour] > best:
                best = counts[hour]
                busiest = hour_label(hour)
        return {"hours": hours, "busiest": busiest, "today_total": sum(counts)}

    # ==================================================================
    # Tools page and export
    # ==================================================================
    def inside(self):
        """What the data structures look like right now (for the Tools page)."""
        store = self._store
        with store.lock:
            preview = [{"index": i, "id": item[2], "priority": item[0], "label": PRIORITY_NAMES[item[0]]}
                       for i, item in enumerate(store.waiting.data[:12])]
            return {
                "heap_size": len(store.waiting),
                "heap_preview": preview,
                "table": store.tickets.stats(),
                "undo_depth": self._history.undo_depth,
                "redo_depth": self._history.redo_depth,
                "sample_count": sum(1 for t in store.tickets.values() if t.get("is_sample")),
                "buildings_file": os.path.abspath(self._buildings_file) if self._buildings_file else "",
            }

    def export_rows(self):
        """Every ticket as rows of text, oldest first (for the CSV and PDF export)."""
        with self._store.lock:
            tickets = merge_sort(list(self._store.tickets.values()), key=lambda t: t["seq"])
        return [[t["id"], t["issue"], t["building"], t["room"], t["reporter"], PRIORITY_NAMES[t["priority"]],
                 t["status"], t["handled_by"], t["created_at"].replace("T", " "), t["updated_at"].replace("T", " ")]
                for t in tickets]
