"""Small helpers for tickets. They keep no data, so each one is easy to read and easy to test.

  IDs       'T-1042', '1042' and 't1042' all mean the same ticket
  Times     the format the database uses, "5 minutes ago", the labels of the hourly chart
  Pages     how many pages a list has
  Checks    the rules for a new ticket (every message here is shown to the person who typed it)
  Access    who is staff, and which tickets a person may see
"""
import re
from datetime import datetime

from ...errors import ValidationError
from ...settings import (
    MAX_BUILDING_LENGTH,
    MAX_ISSUE_LENGTH,
    MAX_REPORTER_LENGTH,
    MAX_ROOM_LENGTH,
    PRIORITY_NAMES,
    STAFF_ROLES,
)

ID_PATTERN = re.compile(r"^(T-?)?\d+$", re.IGNORECASE)


# ---------------------------------------------------------------- IDs
def normalize_ticket_id(raw):
    """'1042', 't1042' and 'T-1042' all become 'T-1042'."""
    text = str(raw).strip().upper().replace(" ", "")
    if text.isdigit():
        return "T-" + text
    if text.startswith("T") and not text.startswith("T-") and text[1:].isdigit():
        return "T-" + text[1:]
    return text


# ---------------------------------------------------------------- times and text
def stamp(moment=None):
    """A time as text, the way the database keeps it: 2026-11-11T09:30:00."""
    return (moment or datetime.now()).strftime("%Y-%m-%dT%H:%M:%S")


def minutes_since(iso):
    return max(0, int((datetime.now() - datetime.fromisoformat(iso)).total_seconds() // 60))


def hour_label(hour):
    """13 -> '1 PM'"""
    return f"{hour % 12 or 12} {'AM' if hour < 12 else 'PM'}"


def short(text, length=50):
    """Cut a long text so it fits in one line of the audit trail."""
    return text if len(text) <= length else text[: length - 1] + "…"


# ---------------------------------------------------------------- pages
def paginate(total, page_number, size):
    """(number of pages, the page to show). A page number that is too big or too small is moved into range."""
    pages = max(1, -(-total // size))
    return pages, min(max(1, page_number), pages)


# ---------------------------------------------------------------- who can see what
def is_staff(actor):
    return actor["role"] in STAFF_ROLES


def visible_to(actor, ticket):
    """Staff see every ticket. A faculty member sees only the tickets they sent."""
    return is_staff(actor) or ticket["created_by"] == actor["key"]


# ---------------------------------------------------------------- checking input
def parse_priority(value):
    """The priority as a number from 1 to 4. Anything else is a mistake by the person."""
    try:
        priority = int(value)
    except (TypeError, ValueError):
        priority = 0
    if priority not in PRIORITY_NAMES:
        raise ValidationError("Choose a priority.")
    return priority


def clean_new_ticket(issue, reporter, building, room, priority):
    """Trim the text of a new ticket and check it. Returns the cleaned values or raises a ValidationError."""
    issue = str(issue or "").strip()
    reporter = str(reporter or "").strip()
    building = " ".join(str(building or "").split())
    room = " ".join(str(room or "").split())

    if not issue:
        raise ValidationError("Describe the problem before adding the ticket.")
    if len(issue) > MAX_ISSUE_LENGTH:
        raise ValidationError(f"Keep the problem description under {MAX_ISSUE_LENGTH} characters.")
    if not reporter:
        raise ValidationError("Enter the name of the person who reported it.")
    if len(reporter) > MAX_REPORTER_LENGTH:
        raise ValidationError(f"Keep the name under {MAX_REPORTER_LENGTH} characters.")
    if not building:
        raise ValidationError("Enter the building.")
    if len(building) > MAX_BUILDING_LENGTH:
        raise ValidationError(f"Keep the building name under {MAX_BUILDING_LENGTH} characters.")
    if not room:
        raise ValidationError("Enter the room.")
    if len(room) > MAX_ROOM_LENGTH:
        raise ValidationError(f"Keep the room under {MAX_ROOM_LENGTH} characters.")
    return issue, reporter, building, room, parse_priority(priority)
