"""The shared base of the account service: the data an account lives in, and the checks every account action needs.

There are three kinds of account:
  Administrator  exactly one. Made on the Setup page. It cannot be disabled or made twice.
  IT Staff       added by the administrator. They handle the tickets.
  Faculty        ask for an account by themselves, but only if the administrator put their employee ID in the roster.
                 They prove their email with a code (see recovery.py). The account stays "waiting for approval"
                 and cannot log in until the administrator approves it.

Where the data structures are used:
  HashTable   every account is stored by username, so a login finds the account without checking all of them.
              A second one finds an account by its email address (log in with an email, forgot password).
              A third one counts failed logins per username (for the temporary lockout).
  merge_sort  lists of accounts are shown in the order they were created.

The actions themselves are in the other files of this folder, one file for each job, and service.py puts them together.
"""
import re
import secrets
import threading
import time
from datetime import datetime

from ...algorithms import merge_sort
from ...data_structures import HashTable
from ...errors import ConflictError, NotFoundError, ValidationError
from ...settings import MAX_USERNAME_LENGTH, MIN_USERNAME_LENGTH, PASSWORD_ITERATIONS, ROLE_ADMIN, ROLE_LABELS, ROLE_STAFF
from .names import clean_part, make_full_name, split_legacy
from .passwords import hash_password, password_problems

_USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]+$")

# The messages and the statuses that more than one file uses.
NOT_IN_ROSTER = "This employee ID is not in the faculty list. Ask your administrator."
ALREADY_SIGNED_UP = "An account already exists for this person."
ALREADY_REQUESTED = "A request for this person is already waiting for the administrator."
NOT_APPROVED_YET = "Your account is waiting for the administrator's approval. We will email you when it is ready."
STATUS_NOT_SIGNED_UP = "Not signed up yet"
STATUS_PENDING = "Waiting for approval"
STATUS_ACTIVE = "Account created"
STATUS_DISABLED = "Disabled"


def _now():
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


class AccountCore:
    """The state every account action works on, and the helpers they share."""

    def __init__(self, database, audit, roster, pictures, iterations=PASSWORD_ITERATIONS, clock=time.monotonic):
        self._db = database
        self._audit = audit
        self._roster = roster
        self._pictures = pictures
        self._iterations = iterations
        self._clock = clock
        self._lock = threading.RLock()
        self._users = HashTable()      # username_key -> account
        self._emails = HashTable()     # email -> username_key
        self._failed = HashTable()     # username_key -> {"count": n, "until": time}
        # Used to take the same time when the username does not exist (so nobody can guess usernames by speed).
        self._dummy_hash = hash_password("not-a-real-password", iterations)

    def load(self):
        """Read every account from the database into the hash tables. Called once when the program starts."""
        with self._lock:
            self._users = HashTable()
            self._emails = HashTable()
            for row in self._db.load_users():
                row["is_active"] = bool(row["is_active"])
                row["approved"] = bool(row["approved"])
                if not row["first_name"] and not row["last_name"]:               # an account made by an earlier version: one full name
                    row["first_name"], row["last_name"] = split_legacy(row["full_name"])
                full_name = make_full_name(row["first_name"], row["last_name"])
                if row["full_name"] != full_name:                                # a name saved with an initial, like "Melvin E. Agnote"
                    row["full_name"] = full_name
                    self._db.update_name(row["username_key"], row["first_name"], row["last_name"], full_name)
                self._users.put(row["username_key"], row)
                if row["email"]:
                    self._emails.put(row["email"], row["username_key"])

    def secret_key(self):
        """The key that signs the login cookie. Created once and saved in the database."""
        value = self._db.get_setting("secret_key")
        if value is None:
            value = secrets.token_hex(32)
            self._db.set_setting("secret_key", value)
        return value

    def has_users(self):
        with self._lock:
            return len(self._users) > 0

    def get(self, key):
        with self._lock:
            return self._users.get(str(key or "").strip().lower())

    @staticmethod
    def public(user):
        """The account without its password hash. Safe to send to the browser."""
        return {
            "id": user["id"],
            "username": user["username"],
            "key": user["username_key"],
            "full_name": user["full_name"],
            "first_name": user["first_name"],
            "last_name": user["last_name"],
            "role": user["role"],
            "role_label": ROLE_LABELS[user["role"]],
            "is_active": user["is_active"],
            "approved": user["approved"],
            "created_at": user["created_at"],
            "building": user["building"],
            "email": user["email"],
            "has_photo": bool(user["photo"]),
            "photo_version": user["photo"],
        }

    def list_staff_accounts(self):
        """The administrator and the IT staff, in the order they were created."""
        with self._lock:
            people = [self.public(u) for u in self._users.values() if u["role"] in (ROLE_ADMIN, ROLE_STAFF)]
            return merge_sort(people, key=lambda u: u["id"])

    def _require(self, key):
        user = self._users.get(str(key or "").strip().lower())
        if user is None:
            raise NotFoundError("That account does not exist.")
        return user

    @staticmethod
    def _clean_names(first_name, last_name):
        """The first name and the last name, each checked. Gives back (first, last)."""
        return clean_part(first_name, "first name"), clean_part(last_name, "last name")

    def _clean_username(self, username):
        """A username for the administrator or for IT staff: letters, numbers and underscores only."""
        username = str(username or "").strip()
        if not MIN_USERNAME_LENGTH <= len(username) <= MAX_USERNAME_LENGTH or not _USERNAME_PATTERN.match(username):
            raise ValidationError(
                f"Username must be {MIN_USERNAME_LENGTH} to {MAX_USERNAME_LENGTH} letters, numbers or underscores.")
        if self._users.contains(username.lower()):
            raise ConflictError("That username is already taken.")
        return username

    @staticmethod
    def _check_password(password, confirm=None):
        password = str(password or "")
        problems = password_problems(password)
        if problems:
            raise ValidationError("Password needs " + ", ".join(problems) + ".")
        if confirm is not None and password != str(confirm):
            raise ValidationError("The two passwords do not match.")
        return password

    def _check_email_free(self, email, ignoring=None):
        """An address belongs to one account only. `ignoring` is the account that may keep its own address."""
        owner = self._emails.get(email)
        if owner and owner != ignoring:
            raise ConflictError("An account already uses this email address.")

    def _create(self, first_name, last_name, username, password, role, building="", email="", approved=True):
        """Save a new account in the database and in the hash tables. Every kind of account is made here."""
        user = {
            "id": None, "username": username, "username_key": username.lower(),
            "full_name": make_full_name(first_name, last_name),
            "first_name": first_name, "last_name": last_name,
            "role": role, "is_active": True, "password_hash": hash_password(password, self._iterations),
            "created_at": _now(), "building": building, "photo": "", "email": email, "approved": approved,
        }
        user["id"] = self._db.insert_user(user)
        self._users.put(user["username_key"], user)
        if email:
            self._emails.put(email, user["username_key"])
        return user
