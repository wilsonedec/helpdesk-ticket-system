"""The faculty roster: the list of people who are allowed to create an account.

The administrator fills it in (one by one, or from a CSV file). Each person has a name, an office (building),
a position and, when known, an email address. A person who is not in the roster cannot sign up.

Every person gets a short username (their "handle", like marione or lloyd) made from their name. It is the
username of their account later. Every entry is kept in a hash table by that handle, so finding one person
never means checking the whole list.
"""
import csv
import io
import re
import threading
import unicodedata
from datetime import datetime

from ...algorithms import merge_sort
from ...data_structures import HashTable
from ...errors import ConflictError, NotFoundError, ValidationError
from ...settings import (
    MAX_BUILDING_LENGTH,
    MAX_NAME_LENGTH,
    MAX_POSITION_LENGTH,
    MAX_USERNAME_LENGTH,
    MIN_NAME_LENGTH,
    MIN_USERNAME_LENGTH,
    ROSTER_CSV_MAX_BYTES,
    ROSTER_MAX_ROWS,
)
from .email_check import clean_email

HANDLE_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")
CSV_REQUIRED = ("full_name",)
CSV_OPTIONAL = ("employee_id", "building", "position", "email")


def _letters(text):
    """'Piñas' -> 'pinas': lower case, no accents, only letters and numbers."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]", "", plain.lower())


def make_handle(full_name, taken):
    """A short username from a name: the first name (marione), then with the last name's first letter, then with numbers.

    `taken(handle)` says whether a handle is already used.
    """
    words = [_letters(w) for w in full_name.split() if _letters(w)]
    first = words[0] if words else "user"
    last_initial = words[-1][0] if len(words) > 1 else ""
    base = (first if len(first) >= MIN_USERNAME_LENGTH else first + (words[-1] if len(words) > 1 else "user"))[:MAX_USERNAME_LENGTH - 2]
    for candidate in (base, base + last_initial):
        if len(candidate) >= MIN_USERNAME_LENGTH and not taken(candidate):
            return candidate
    number = 2
    while taken(f"{base}{number}"):
        number += 1
    return f"{base}{number}"


def clean_person(employee_id, full_name, building, position="", email=""):
    """Check one roster row. Returns the cleaned values or raises ValidationError.

    The handle (employee_id) may be left empty. Then it is made from the name later.
    """
    employee_id = str(employee_id or "").strip()
    full_name = " ".join(str(full_name or "").split())
    building = " ".join(str(building or "").split())
    position = " ".join(str(position or "").split())
    if employee_id and (not MIN_USERNAME_LENGTH <= len(employee_id) <= MAX_USERNAME_LENGTH or not HANDLE_PATTERN.match(employee_id)):
        raise ValidationError(f"The username must be {MIN_USERNAME_LENGTH} to {MAX_USERNAME_LENGTH} letters, numbers, dashes or underscores.")
    if not MIN_NAME_LENGTH <= len(full_name) <= MAX_NAME_LENGTH:
        raise ValidationError(f"The name must be {MIN_NAME_LENGTH} to {MAX_NAME_LENGTH} characters.")
    if len(building) > MAX_BUILDING_LENGTH:
        raise ValidationError(f"The office must be at most {MAX_BUILDING_LENGTH} characters.")
    if len(position) > MAX_POSITION_LENGTH:
        raise ValidationError(f"The position must be at most {MAX_POSITION_LENGTH} characters.")
    return employee_id, full_name, building, position, clean_email(email, required=False)


class RosterService:
    def __init__(self, database):
        self._db = database
        self._entries = HashTable()      # employee_key (the handle in lower case) -> entry
        self._lock = threading.RLock()

    def load(self):
        with self._lock:
            self._entries = HashTable()
            for row in self._db.load_all():
                self._entries.put(row["employee_key"], row)

    def get(self, employee_id):
        with self._lock:
            return self._entries.get(str(employee_id or "").strip().lower())

    def all(self):
        with self._lock:
            return merge_sort(list(self._entries.values()), key=lambda e: e["full_name"].lower())

    def buildings(self):
        with self._lock:
            names = {e["building"] for e in self._entries.values() if e["building"]}
        return merge_sort(list(names))

    @staticmethod
    def _entry(employee_id, full_name, building, position, email):
        return {
            "employee_key": employee_id.lower(), "employee_id": employee_id, "full_name": full_name, "building": building,
            "position": position, "email": email, "created_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        }

    def _email_owner(self, email):
        """The roster entry that already uses this email, or None."""
        for entry in self._entries.values():
            if entry["email"] and entry["email"] == email:
                return entry
        return None

    def _handle_for(self, employee_id, full_name, blocked, also_taken=()):
        if employee_id:
            return employee_id
        return make_handle(full_name, lambda h: self._entries.contains(h.lower()) or blocked(h.lower()) or h.lower() in also_taken)

    def add(self, employee_id, full_name, building, position="", email="", blocked=lambda key: False):
        employee_id, full_name, building, position, email = clean_person(employee_id, full_name, building, position, email)
        with self._lock:
            employee_id = self._handle_for(employee_id, full_name, blocked)
            if self._entries.contains(employee_id.lower()):
                raise ConflictError("That username is already in the roster.")
            if email and self._email_owner(email):
                raise ConflictError("That email is already used by another person in the roster.")
            entry = self._entry(employee_id, full_name, building, position, email)
            self._db.insert(entry)
            self._entries.put(entry["employee_key"], entry)
            return entry

    def update(self, employee_id, full_name, building, position, email):
        """Edit a person's details. The username (handle) does not change."""
        _, full_name, building, position, email = clean_person("", full_name, building, position, email)
        with self._lock:
            entry = self.get(employee_id)
            if entry is None:
                raise NotFoundError("That person is not in the roster.")
            owner = self._email_owner(email) if email else None
            if owner and owner["employee_key"] != entry["employee_key"]:
                raise ConflictError("That email is already used by another person in the roster.")
            entry.update(full_name=full_name, building=building, position=position, email=email)
            self._db.update(entry)
            return entry

    def set_email(self, employee_id, email):
        """Used when an account's email changes, so the roster stays in step."""
        with self._lock:
            entry = self.get(employee_id)
            if entry is not None and entry["email"] != email:
                entry["email"] = email
                self._db.update(entry)

    def import_csv(self, text, blocked=lambda key: False):
        """Add many people from CSV text. Good rows are added and bad rows are reported, so one typo does not stop the rest.

        Needs the column full_name. The columns building, position, email and employee_id are optional.
        `blocked(key)` says whether a username is already used by an account.
        """
        text = str(text or "").lstrip("\ufeff")
        if len(text.encode("utf-8")) > ROSTER_CSV_MAX_BYTES:
            raise ValidationError("That file is too big.")
        reader = csv.DictReader(io.StringIO(text))
        columns = {(name or "").strip().lower(): name for name in (reader.fieldnames or [])}
        if any(c not in columns for c in CSV_REQUIRED):
            raise ValidationError("The CSV needs a full_name column. Optional columns: building, position, email, employee_id.")
        rows = list(reader)
        if len(rows) > ROSTER_MAX_ROWS:
            raise ValidationError(f"Import at most {ROSTER_MAX_ROWS} people at a time.")

        added = []
        skipped = []
        with self._lock:
            seen_handles = set()
            seen_emails = set()
            seen_names = {e["full_name"].lower() for e in self._entries.values()}     # loading the same list twice adds nobody twice
            for line, row in enumerate(rows, start=2):                 # line 1 is the header
                values = [row.get(columns[c]) if c in columns else "" for c in ("employee_id", "full_name", "building", "position", "email")]
                if not any((v or "").strip() for v in values):
                    continue                                              # a blank line
                try:
                    employee_id, full_name, building, position, email = clean_person(*values)
                except ValidationError as error:
                    skipped.append({"line": line, "reason": error.message})
                    continue
                if not employee_id and full_name.lower() in seen_names:
                    skipped.append({"line": line, "reason": f"{full_name} is already in the roster."})
                    continue
                handle = self._handle_for(employee_id, full_name, blocked, seen_handles)
                key = handle.lower()
                if self._entries.contains(key) or key in seen_handles:
                    skipped.append({"line": line, "reason": f"{handle} is already in the roster."})
                elif blocked(key):
                    skipped.append({"line": line, "reason": f"An account already uses the username {handle}."})
                elif email and (email in seen_emails or self._email_owner(email)):
                    skipped.append({"line": line, "reason": f"The email {email} is already in the roster."})
                else:
                    added.append(self._entry(handle, full_name, building, position, email))
                    seen_handles.add(key)
                    seen_names.add(full_name.lower())
                    if email:
                        seen_emails.add(email)
            if added:
                self._db.insert_many(added)
                for entry in added:
                    self._entries.put(entry["employee_key"], entry)
        return {"added": len(added), "skipped": skipped}

    def remove(self, employee_id):
        with self._lock:
            entry = self.get(employee_id)
            if entry is None:
                raise NotFoundError("That person is not in the roster.")
            self._db.delete(entry["employee_key"])
            self._entries.remove(entry["employee_key"])
            return entry
