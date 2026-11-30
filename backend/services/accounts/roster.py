"""The faculty roster: the list of people who are allowed to ask for an account.

The administrator fills it in (one by one, or from a CSV file). Each person has:
  - an employee ID, for example 2026-0001. It is their username later, and it is the one thing that finds them.
  - a first name and a last name, kept in separate columns
  - an office (building), a position and, when known, an email address

A person who is not in the roster cannot ask for an account. On the Create account page the person types only
their employee ID, and the system fills in the name from this list. Every entry is kept in a hash table by the
employee ID, so finding one person never means checking the whole list.
"""
import csv
import io
import re
import threading
from datetime import datetime

from ...algorithms import merge_sort
from ...data_structures import HashTable
from ...errors import ConflictError, NotFoundError, ValidationError
from ...settings import (
    MAX_BUILDING_LENGTH,
    MAX_POSITION_LENGTH,
    MAX_USERNAME_LENGTH,
    MIN_USERNAME_LENGTH,
    ROSTER_CSV_MAX_BYTES,
    ROSTER_MAX_ROWS,
)
from .email_check import clean_email
from .names import clean_part, make_full_name, split_legacy      # make_full_name is used by the tests too

HANDLE_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")
CSV_REQUIRED = ("employee_id", "first_name", "last_name")
CSV_FIELDS = ("employee_id", "first_name", "last_name", "building", "position", "email")        # in the order clean_person takes them
CSV_HELP = ("The CSV needs the columns employee_id, first_name and last_name. "
            "Optional columns: building, position, email.")


def clean_person(employee_id, first_name, last_name, building, position="", email=""):
    """Check one roster row. Returns the cleaned values in a dictionary, or raises ValidationError."""
    employee_id = str(employee_id or "").strip()
    if not employee_id:
        raise ValidationError("Enter the employee ID, for example 2026-0001.")
    if not MIN_USERNAME_LENGTH <= len(employee_id) <= MAX_USERNAME_LENGTH or not HANDLE_PATTERN.match(employee_id):
        raise ValidationError(f"The employee ID must be {MIN_USERNAME_LENGTH} to {MAX_USERNAME_LENGTH} letters, numbers or dashes, for example 2026-0001.")
    first_name = clean_part(first_name, "first name")
    last_name = clean_part(last_name, "last name")
    building = " ".join(str(building or "").split())
    position = " ".join(str(position or "").split())
    if len(building) > MAX_BUILDING_LENGTH:
        raise ValidationError(f"The office must be at most {MAX_BUILDING_LENGTH} characters.")
    if len(position) > MAX_POSITION_LENGTH:
        raise ValidationError(f"The position must be at most {MAX_POSITION_LENGTH} characters.")
    return {
        "employee_id": employee_id, "first_name": first_name, "last_name": last_name,
        "full_name": make_full_name(first_name, last_name),
        "building": building, "position": position, "email": clean_email(email, required=False),
    }


class RosterService:
    """The roster in memory (a hash table by employee ID), with the rules for adding, editing and importing people."""
    def __init__(self, database):
        self._db = database
        self._entries = HashTable()      # employee_key (the employee ID in lower case) -> entry
        self._lock = threading.RLock()

    def load(self):
        """Read the roster from the database. Called once when the program starts."""
        with self._lock:
            self._entries = HashTable()
            for row in self._db.load_all():
                if not row.get("first_name") and not row.get("last_name"):       # a roster saved by the first version: one full name
                    row["first_name"], row["last_name"] = split_legacy(row["full_name"])
                full_name = make_full_name(row["first_name"], row["last_name"])
                if row["full_name"] != full_name:                                # a name saved with an initial, like "Melvin E. Agnote"
                    row["full_name"] = full_name
                    self._db.update(row)
                self._entries.put(row["employee_key"], row)

    def get(self, employee_id):
        with self._lock:
            return self._entries.get(str(employee_id or "").strip().lower())

    def all(self):
        """Everyone in the roster, by last name and then first name."""
        with self._lock:
            return merge_sort(list(self._entries.values()),
                              key=lambda e: (e["last_name"].lower(), e["first_name"].lower(), e["employee_key"]))

    def buildings(self):
        with self._lock:
            names = {e["building"] for e in self._entries.values() if e["building"]}
        return merge_sort(list(names))

    @staticmethod
    def _entry(person):
        return {
            "employee_key": person["employee_id"].lower(), "employee_id": person["employee_id"],
            "full_name": person["full_name"], "first_name": person["first_name"], "last_name": person["last_name"],
            "building": person["building"], "position": person["position"], "email": person["email"],
            "created_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        }

    def _email_owner(self, email):
        """The roster entry that already uses this email, or None."""
        for entry in self._entries.values():
            if entry["email"] and entry["email"] == email:
                return entry
        return None

    def add(self, employee_id, first_name, last_name, building, position="", email="", blocked=lambda key: False):
        """Add one person to the roster. `blocked(key)` says whether an account already uses that employee ID."""
        person = clean_person(employee_id, first_name, last_name, building, position, email)
        key = person["employee_id"].lower()
        with self._lock:
            if self._entries.contains(key) or blocked(key):
                raise ConflictError("That employee ID is already in the roster.")
            if person["email"] and self._email_owner(person["email"]):
                raise ConflictError("That email is already used by another person in the roster.")
            entry = self._entry(person)
            self._db.insert(entry)
            self._entries.put(entry["employee_key"], entry)
            return entry

    def update(self, employee_id, first_name, last_name, building, position, email):
        """Edit a person's details. The employee ID does not change."""
        with self._lock:
            entry = self.get(employee_id)
            if entry is None:
                raise NotFoundError("That person is not in the roster.")
            person = clean_person(entry["employee_id"], first_name, last_name, building, position, email)
            owner = self._email_owner(person["email"]) if person["email"] else None
            if owner and owner["employee_key"] != entry["employee_key"]:
                raise ConflictError("That email is already used by another person in the roster.")
            entry.update(full_name=person["full_name"], first_name=person["first_name"], last_name=person["last_name"],
                         building=person["building"], position=person["position"], email=person["email"])
            self._db.update(entry)
            return entry

    def set_names(self, employee_id, first_name, last_name):
        """Used when a person fixes their own name (Create account, Edit your name), so the roster and the database stay in step."""
        with self._lock:
            entry = self.get(employee_id)
            if entry is None:
                return
            full_name = make_full_name(first_name, last_name)
            if (entry["first_name"], entry["last_name"], entry["full_name"]) != (first_name, last_name, full_name):
                entry.update(first_name=first_name, last_name=last_name, full_name=full_name)
                self._db.update(entry)

    def set_email(self, employee_id, email):
        """Used when an account's email changes, so the roster stays in step."""
        with self._lock:
            entry = self.get(employee_id)
            if entry is not None and entry["email"] != email:
                entry["email"] = email
                self._db.update(entry)

    @staticmethod
    def _read_csv(text):
        """The rows of a CSV text as dictionaries. Refuses a file that is too big or has the wrong columns."""
        text = str(text or "").lstrip("\ufeff")                       # Excel puts an invisible mark at the start
        if len(text.encode("utf-8")) > ROSTER_CSV_MAX_BYTES:
            raise ValidationError("That file is too big.")
        reader = csv.DictReader(io.StringIO(text))
        columns = {(name or "").strip().lower(): name for name in (reader.fieldnames or [])}
        if any(c not in columns for c in CSV_REQUIRED):
            raise ValidationError(CSV_HELP)
        rows = list(reader)
        if len(rows) > ROSTER_MAX_ROWS:
            raise ValidationError(f"Import at most {ROSTER_MAX_ROWS} people at a time.")
        # Give every row the same short keys, whatever the capital letters or spaces of the file's header.
        return [{field: row.get(columns[field]) if field in columns else "" for field in CSV_FIELDS} for row in rows]

    def _why_not_added(self, person, seen_keys, seen_emails, blocked):
        """The reason this person cannot be added (a sentence), or None when they can."""
        key = person["employee_id"].lower()
        email = person["email"]
        if self._entries.contains(key) or key in seen_keys:
            return f"{person['employee_id']} is already in the roster."
        if blocked(key):
            return f"An account already uses {person['employee_id']}."
        if email and (email in seen_emails or self._email_owner(email)):
            return f"The email {email} is already in the roster."
        return None

    def import_csv(self, text, blocked=lambda key: False):
        """Add many people from CSV text. Good rows are added and bad rows are reported, so one typo does not stop the rest.

        Needs the columns employee_id, first_name and last_name. The columns building, position and email are optional
        (a leftover middle initial column is ignored). `blocked(key)` says whether an employee ID is already used by an account.
        """
        rows = self._read_csv(text)
        added = []
        skipped = []
        with self._lock:
            seen_keys = set()
            seen_emails = set()
            for line, row in enumerate(rows, start=2):                 # line 1 is the header
                if not any((value or "").strip() for value in row.values()):
                    continue                                              # a blank line
                try:
                    person = clean_person(*(row[field] for field in CSV_FIELDS))
                except ValidationError as error:
                    skipped.append({"line": line, "reason": error.message})
                    continue
                reason = self._why_not_added(person, seen_keys, seen_emails, blocked)
                if reason:
                    skipped.append({"line": line, "reason": reason})
                    continue
                added.append(self._entry(person))
                seen_keys.add(person["employee_id"].lower())
                if person["email"]:
                    seen_emails.add(person["email"])
            if added:
                self._db.insert_many(added)
                for entry in added:
                    self._entries.put(entry["employee_key"], entry)
        return {"added": len(added), "skipped": skipped}

    def remove(self, employee_id):
        """Take a person out of the roster."""
        with self._lock:
            entry = self.get(employee_id)
            if entry is None:
                raise NotFoundError("That person is not in the roster.")
            self._db.delete(entry["employee_key"])
            self._entries.remove(entry["employee_key"])
            return entry
