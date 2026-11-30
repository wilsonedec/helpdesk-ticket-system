"""The administrator's view of the faculty roster: who is in it, and whether each person has an account.

The roster itself (the list and its rules) is in roster.py. This part joins it with the accounts.
"""
from ...errors import ConflictError
from ..audit_trail import CATEGORY_ACCOUNT
from .core import STATUS_ACTIVE, STATUS_DISABLED, STATUS_NOT_SIGNED_UP, STATUS_PENDING


class RosterAdminMixin:
    """Needs the shared state of AccountCore (self._users, self._roster, self._audit, ...)."""

    def roster_overview(self):
        """Every person in the roster, and whether they have asked for an account."""
        with self._lock:
            rows = []
            for entry in self._roster.all():
                user = self._users.get(entry["employee_key"])
                status = (STATUS_NOT_SIGNED_UP if user is None
                          else STATUS_PENDING if not user["approved"]
                          else STATUS_ACTIVE if user["is_active"] else STATUS_DISABLED)
                named = user or entry                     # a person who corrected their name at Create account: the administrator sees that name
                rows.append({
                    "employee_id": entry["employee_id"], "key": entry["employee_key"], "username": entry["employee_id"],
                    "full_name": named["full_name"], "first_name": named["first_name"], "last_name": named["last_name"],
                    "building": entry["building"], "status": status,
                    "position": entry["position"], "email": user["email"] if user and user["email"] else entry["email"],
                    "has_account": user is not None, "is_pending": user is not None and not user["approved"],
                    "has_photo": bool(user and user["photo"]), "photo_version": user["photo"] if user else "",
                })
            return rows

    def roster_add(self, actor, employee_id, first_name, last_name, building, position="", email=""):
        """Add one person. The employee ID is the username they will have."""
        with self._lock:
            entry = self._roster.add(employee_id, first_name, last_name, building, position, email,
                                     blocked=self._users.contains)
            self._audit.record(actor["username"], CATEGORY_ACCOUNT, "Added to roster", f"{entry['full_name']} ({entry['employee_id']})")
            return entry

    def roster_update(self, actor, employee_id, first_name, last_name, building, position, email):
        """Edit a person in the roster. Their email is where the sign up code goes, so it must be right."""
        with self._lock:
            if self._users.contains(str(employee_id or "").strip().lower()):
                raise ConflictError("This person already has an account. Change the email of the account instead.")
            entry = self._roster.update(employee_id, first_name, last_name, building, position, email)
            self._audit.record(actor["username"], CATEGORY_ACCOUNT, "Edited roster", f"{entry['full_name']} ({entry['employee_id']})")
            return entry

    def roster_import(self, actor, csv_text):
        with self._lock:
            result = self._roster.import_csv(csv_text, blocked=self._users.contains)
            self._audit.record(actor["username"], CATEGORY_ACCOUNT, "Imported roster",
                               f"{result['added']} added, {len(result['skipped'])} skipped")
            return result

    def roster_remove(self, actor, employee_id):
        with self._lock:
            if self._users.contains(str(employee_id or "").strip().lower()):
                raise ConflictError("This person already has an account. Disable the account instead.")
            entry = self._roster.remove(employee_id)
            self._audit.record(actor["username"], CATEGORY_ACCOUNT, "Removed from roster", entry["employee_id"])
            return entry
