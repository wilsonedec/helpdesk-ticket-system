"""A faculty member asks for an account, and the administrator approves or rejects the request.

  1. The person types their employee ID. `lookup_employee` finds them in the roster and gives back their name.
  2. They confirm or fix their first name and last name, confirm their email with a code (see recovery.py) and choose a password.
     `register_faculty` makes the account, but it is "waiting for approval" and cannot log in yet.
  3. The administrator presses Approve (`approve`) or Reject (`reject`).
"""
from ...errors import ConflictError, NotFoundError, ValidationError
from ...settings import ROLE_FACULTY
from ..audit_trail import CATEGORY_ACCOUNT
from .core import ALREADY_REQUESTED, ALREADY_SIGNED_UP, NOT_IN_ROSTER
from .email_check import clean_email


class SignUpMixin:
    """Needs the shared state and checks of AccountCore (self._users, self._roster, self._create, ...)."""

    def lookup_employee(self, employee_id):
        """Used by the Create account page: is this employee ID in the roster, and free to ask for an account?

        Gives back the name in two parts, so the page can fill in the first name and the last name.
        """
        with self._lock:
            entry = self._roster.get(employee_id)
            if entry is None:
                raise NotFoundError(NOT_IN_ROSTER)
            user = self._users.get(entry["employee_key"])
            if user is not None:
                raise ConflictError(ALREADY_SIGNED_UP if user["approved"] else ALREADY_REQUESTED)
            return {"employee_id": entry["employee_id"], "full_name": entry["full_name"], "first_name": entry["first_name"],
                    "last_name": entry["last_name"], "building": entry["building"]}

    def check_signup(self, email, employee_id):
        """Everything about a sign up that can be checked before the code is used. Returns the roster entry."""
        with self._lock:
            person = self.lookup_employee(employee_id)
            self._check_email_free(email)
            entry = self._roster.get(person["employee_id"])
            if entry["email"] and entry["email"] != email:
                raise ValidationError("This name is registered with a different email address. Ask your administrator.")
            return entry

    def register_faculty(self, employee_id, first_name, last_name, password, confirm, email=""):
        """Create account page. The building comes from the roster. The name is filled in from the roster, and the person
        can correct it (the administrator may have typed it wrong). The name they give is the one the account gets.

        The account is made but "waiting for approval": it cannot log in until the administrator approves it (see approve).
        With an email (the normal way), the email must match the roster if the administrator already entered one.
        """
        with self._lock:
            email = clean_email(email, required=False)
            person = self.lookup_employee(employee_id)
            if email:
                self.check_signup(email, employee_id)
            first_name, last_name = self._clean_names(first_name or person["first_name"], last_name or person["last_name"])
            password = self._check_password(password, confirm)
            user = self._create(first_name, last_name, person["employee_id"], password,
                                ROLE_FACULTY, person["building"], email, approved=False)
            self._audit.record(user["username"], CATEGORY_ACCOUNT, "Asked for an account", f"{user['full_name']} is waiting for approval")
            return self.public(user)

    def pending_count(self):
        """How many requests for an account wait for the administrator."""
        with self._lock:
            return sum(1 for u in self._users.values() if not u["approved"])

    def approve(self, actor, key):
        """The administrator lets a person in. From now on they can log in."""
        with self._lock:
            user = self._require(key)
            if user["approved"]:
                raise ConflictError("This account is already approved.")
            user["approved"] = True
            self._db.update_approved(user["username_key"], True)
            if user["email"]:
                self._roster.set_email(user["username_key"], user["email"])            # the roster keeps the confirmed email
            self._roster.set_names(user["username_key"], user["first_name"], user["last_name"])        # and the name the person corrected
            self._audit.record(actor["username"], CATEGORY_ACCOUNT, "Approved account", f"{user['full_name']} ({user['username']})")
            return self.public(user)

    def reject(self, actor, key):
        """The administrator says no. The request is removed, and the person stays in the roster so they can ask again."""
        with self._lock:
            user = self._require(key)
            if user["approved"]:
                raise ConflictError("This account is already approved. Disable it instead.")
            removed = self.public(user)
            self._db.delete_user(user["username_key"])
            self._users.remove(user["username_key"])
            if user["email"]:
                self._emails.remove(user["email"])
            self._audit.record(actor["username"], CATEGORY_ACCOUNT, "Rejected account", f"{user['full_name']} ({user['username']})")
            return removed
