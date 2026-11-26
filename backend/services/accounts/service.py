"""Accounts: first-time setup, sign up, login, passwords, photos, and the faculty roster rules.

There are three kinds of account:
  Administrator  exactly one. Made on the Setup page. It cannot be disabled or made twice.
  IT Staff       added by the administrator. They handle the tickets.
  Faculty        sign up by themselves, but only if the administrator put their name in the roster.
                 They prove their email with a code (see accounts/recovery.py).

Where the data structures are used:
  HashTable   every account is stored by username, so a login finds the account without checking all of them.
              A second one finds an account by its email address (log in with an email, forgot password).
              A third one counts failed logins per username (for the temporary lockout).
  merge_sort  lists of accounts are shown in the order they were created.
"""
import re
import secrets
import threading
import time
from datetime import datetime

from ...algorithms import merge_sort
from ...data_structures import HashTable
from ...errors import AuthError, ConflictError, NotFoundError, PermissionDenied, TooManyAttempts, ValidationError
from ...settings import (
    LOCKOUT_SECONDS,
    MAX_FAILED_LOGINS,
    MAX_NAME_LENGTH,
    MAX_USERNAME_LENGTH,
    MIN_NAME_LENGTH,
    MIN_USERNAME_LENGTH,
    PASSWORD_ITERATIONS,
    ROLE_ADMIN,
    ROLE_FACULTY,
    ROLE_LABELS,
    ROLE_STAFF,
)
from ..audit_trail import CATEGORY_ACCOUNT
from .email_check import clean_email
from .passwords import hash_password, password_problems, verify_password

_USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]+$")

NOT_IN_ROSTER = "This name is not in the faculty list. Ask your administrator."
ALREADY_SIGNED_UP = "An account already exists for this person."
STATUS_NOT_SIGNED_UP = "Not signed up yet"
STATUS_ACTIVE = "Account created"
STATUS_DISABLED = "Disabled"


def _now():
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


class AccountService:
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

    # ------------------------------------------------------------------
    # Loading and reading
    # ------------------------------------------------------------------
    def load(self):
        with self._lock:
            self._users = HashTable()
            self._emails = HashTable()
            for row in self._db.load_users():
                row["is_active"] = bool(row["is_active"])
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
            "role": user["role"],
            "role_label": ROLE_LABELS[user["role"]],
            "is_active": user["is_active"],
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

    # ------------------------------------------------------------------
    # Checks
    # ------------------------------------------------------------------
    @staticmethod
    def _clean_name(full_name):
        full_name = " ".join(str(full_name or "").split())
        if not MIN_NAME_LENGTH <= len(full_name) <= MAX_NAME_LENGTH:
            raise ValidationError(f"Enter the full name ({MIN_NAME_LENGTH} to {MAX_NAME_LENGTH} characters).")
        return full_name

    def _clean_username(self, username):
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

    def _create(self, full_name, username, password, role, building="", email=""):
        user = {
            "id": None, "username": username, "username_key": username.lower(), "full_name": full_name,
            "role": role, "is_active": True, "password_hash": hash_password(password, self._iterations),
            "created_at": _now(), "building": building, "photo": "", "email": email,
        }
        user["id"] = self._db.insert_user(user)
        self._users.put(user["username_key"], user)
        if email:
            self._emails.put(email, user["username_key"])
        return user

    # ------------------------------------------------------------------
    # Creating accounts
    # ------------------------------------------------------------------
    def setup_admin(self, full_name, username, password, confirm, email=""):
        """The one and only administrator. Only works while there are no accounts at all."""
        with self._lock:
            if self.has_users():
                raise ConflictError("Setup is already done. Please log in.")
            full_name = self._clean_name(full_name)
            username = self._clean_username(username)
            email = clean_email(email, required=False)
            password = self._check_password(password, confirm)
            user = self._create(full_name, username, password, ROLE_ADMIN, email=email)
            self._audit.record(username, CATEGORY_ACCOUNT, "Setup complete", "Administrator account created")
            return self.public(user)

    def create_staff(self, actor, full_name, username, password, confirm, email=""):
        """The administrator adds a member of the IT staff. With an email, they can use Forgot password."""
        with self._lock:
            full_name = self._clean_name(full_name)
            username = self._clean_username(username)
            email = clean_email(email, required=False)
            if email:
                self._check_email_free(email)
            password = self._check_password(password, confirm)
            user = self._create(full_name, username, password, ROLE_STAFF, email=email)
            self._audit.record(actor["username"], CATEGORY_ACCOUNT, "Created account", f"{username} as IT Staff")
            return self.public(user)

    def lookup_employee(self, employee_id):
        """Used by the Create account page: is this ID in the roster, and not signed up yet?"""
        with self._lock:
            entry = self._roster.get(employee_id)
            if entry is None:
                raise NotFoundError(NOT_IN_ROSTER)
            if self._users.contains(entry["employee_key"]):
                raise ConflictError(ALREADY_SIGNED_UP)
            return {"employee_id": entry["employee_id"], "full_name": entry["full_name"], "building": entry["building"]}

    def unclaimed_people(self):
        """The names on the Create account page: people in the roster who have no account yet."""
        with self._lock:
            return [{"key": e["employee_key"], "full_name": e["full_name"], "position": e["position"], "building": e["building"]}
                    for e in self._roster.all() if not self._users.contains(e["employee_key"])]

    def check_email_is_free(self, email):
        """Create account, step 1: no account may use this email yet."""
        with self._lock:
            self._check_email_free(email)

    def check_signup(self, email, employee_id):
        """Everything about a sign up that can be checked before the code is used. Returns the roster entry."""
        with self._lock:
            person = self.lookup_employee(employee_id)
            self._check_email_free(email)
            entry = self._roster.get(person["employee_id"])
            if entry["email"] and entry["email"] != email:
                raise ValidationError("This name is registered with a different email address. Ask your administrator.")
            return entry

    def register_faculty(self, employee_id, password, confirm, email=""):
        """Create account page. The name and building come from the roster, never from the person.

        With an email (the normal way), the email must match the roster if the administrator already entered one.
        If the roster has no email yet, this email is saved there.
        """
        with self._lock:
            email = clean_email(email, required=False)
            person = self.lookup_employee(employee_id)
            if email:
                self.check_signup(email, employee_id)
            password = self._check_password(password, confirm)
            user = self._create(person["full_name"], person["employee_id"], password, ROLE_FACULTY, person["building"], email)
            if email:
                self._roster.set_email(person["employee_id"], email)
            self._audit.record(user["username"], CATEGORY_ACCOUNT, "Created account", "Signed up as Faculty")
            return self.public(user)

    # ------------------------------------------------------------------
    # Login and logout
    # ------------------------------------------------------------------
    def _check_lockout(self, key):
        entry = self._failed.get(key)
        if entry and entry["until"] > self._clock():
            seconds = int(entry["until"] - self._clock()) + 1
            raise TooManyAttempts(f"Too many wrong attempts. Try again in {seconds} seconds.")

    def _count_failure(self, key):
        now = self._clock()
        entry = self._failed.get(key) or {"count": 0, "until": 0.0}
        if entry["until"] and entry["until"] <= now:
            entry = {"count": 0, "until": 0.0}
        entry["count"] += 1
        if entry["count"] >= MAX_FAILED_LOGINS:
            entry = {"count": 0, "until": now + LOCKOUT_SECONDS}
        self._failed.put(key, entry)

    def login(self, username, password):
        key = str(username or "").strip().lower()
        password = str(password or "")
        with self._lock:
            self._check_lockout(key)
            user = self._users.get(self._emails.get(key) if "@" in key else key)      # an email address works as a username
            correct = verify_password(password, user["password_hash"] if user else self._dummy_hash)
            if user is None or not correct:
                self._count_failure(key)
                reason = "Unknown username" if user is None else "Wrong password"
                self._audit.record(key or "(blank)", CATEGORY_ACCOUNT, "Failed login", reason)
                raise AuthError("Wrong username or password.")
            if not user["is_active"]:
                self._audit.record(user["username"], CATEGORY_ACCOUNT, "Failed login", "Account is disabled")
                raise AuthError("This account is disabled. Ask your administrator.")
            self._failed.remove(key)
            self._audit.record(user["username"], CATEGORY_ACCOUNT, "Logged in")
            return self.public(user)

    def logout(self, actor):
        self._audit.record(actor["username"], CATEGORY_ACCOUNT, "Logged out")

    # ------------------------------------------------------------------
    # Managing accounts (administrator)
    # ------------------------------------------------------------------
    def set_active(self, actor, key, is_active):
        with self._lock:
            user = self._require(key)
            if user["role"] == ROLE_ADMIN:
                raise PermissionDenied("The administrator account cannot be disabled.")
            if user["is_active"] == is_active:
                raise ConflictError("The account is already " + ("active." if is_active else "disabled."))
            user["is_active"] = is_active
            self._db.update_active(user["username_key"], is_active)
            self._audit.record(actor["username"], CATEGORY_ACCOUNT,
                               "Enabled account" if is_active else "Disabled account", user["username"])
            return self.public(user)

    def reset_password(self, actor, key, new_password, confirm):
        """The administrator gives someone a new password (for example, after they forgot theirs)."""
        with self._lock:
            user = self._require(key)
            if user["role"] == ROLE_ADMIN:
                raise PermissionDenied("Use Change password for the administrator account.")
            new_password = self._check_password(new_password, confirm)
            user["password_hash"] = hash_password(new_password, self._iterations)
            self._db.update_password(user["username_key"], user["password_hash"])
            self._failed.remove(user["username_key"])              # also lifts a lockout
            self._audit.record(actor["username"], CATEGORY_ACCOUNT, "Reset password", user["username"])
            return self.public(user)

    def change_password(self, actor, current_password, new_password, confirm):
        with self._lock:
            user = self._require(actor["key"])
            if not verify_password(str(current_password or ""), user["password_hash"]):
                self._audit.record(user["username"], CATEGORY_ACCOUNT, "Failed password change", "Wrong current password")
                raise AuthError("Your current password is not correct.")
            new_password = self._check_password(new_password, confirm)
            user["password_hash"] = hash_password(new_password, self._iterations)
            self._db.update_password(user["username_key"], user["password_hash"])
            self._audit.record(user["username"], CATEGORY_ACCOUNT, "Changed password")

    def set_email(self, actor, key, email):
        """The administrator sets (or clears) the email of an account. It is where the reset codes go."""
        email = clean_email(email, required=False)
        with self._lock:
            user = self._require(key)
            if email:
                self._check_email_free(email, ignoring=user["username_key"])
            if user["email"]:
                self._emails.remove(user["email"])
            user["email"] = email
            if email:
                self._emails.put(email, user["username_key"])
            self._db.update_email(user["username_key"], email)
            self._roster.set_email(user["username_key"], email)                  # a faculty member's roster entry follows
            self._audit.record(actor["username"], CATEGORY_ACCOUNT, "Changed email", f"{user['username']}: {email or 'removed'}")
            return self.public(user)

    def account_for_email(self, email):
        """The active account that uses this email, or None. Used by Forgot password."""
        with self._lock:
            user = self._users.get(self._emails.get(email) or "")
            return user if user and user["is_active"] else None

    def set_password_by_email(self, email, new_password, confirm):
        """Forgot password, after the emailed code was right. Also lifts a lockout."""
        with self._lock:
            user = self.account_for_email(email)
            if user is None:
                raise NotFoundError("That account does not exist.")
            new_password = self._check_password(new_password, confirm)
            user["password_hash"] = hash_password(new_password, self._iterations)
            self._db.update_password(user["username_key"], user["password_hash"])
            self._failed.remove(user["username_key"])
            self._audit.record(user["username"], CATEGORY_ACCOUNT, "Reset password", "With the emailed code")
            return self.public(user)

    def check_new_password(self, password, confirm):
        """Check the password rules without changing anything (so a weak password does not use up a code)."""
        return self._check_password(password, confirm)

    # ------------------------------------------------------------------
    # Profile: name and photo
    # ------------------------------------------------------------------
    def change_name(self, actor, full_name):
        """Anyone can edit their own name. Tickets keep the name that was shown when something happened."""
        full_name = self._clean_name(full_name)
        with self._lock:
            user = self._require(actor["key"])
            if user["full_name"] == full_name:
                raise ConflictError("That is already your name.")
            old = user["full_name"]
            user["full_name"] = full_name
            self._db.update_name(user["username_key"], full_name)
            self._audit.record(user["username"], CATEGORY_ACCOUNT, "Changed name", f"{old} to {full_name}")
            return self.public(user)

    def set_photo(self, actor, data):
        with self._lock:
            user = self._require(actor["key"])
            filename = self._pictures.save("profiles", data)
            old = user["photo"]
            user["photo"] = filename
            self._db.update_photo(user["username_key"], filename)
            self._pictures.delete("profiles", old)
            self._audit.record(user["username"], CATEGORY_ACCOUNT, "Changed photo")
            return self.public(user)

    def remove_photo(self, actor):
        with self._lock:
            user = self._require(actor["key"])
            if not user["photo"]:
                raise ConflictError("You do not have a photo to remove.")
            self._pictures.delete("profiles", user["photo"])
            user["photo"] = ""
            self._db.update_photo(user["username_key"], "")
            self._audit.record(user["username"], CATEGORY_ACCOUNT, "Removed photo")
            return self.public(user)

    def photo_file(self, key):
        """(path, mimetype) of someone's photo."""
        with self._lock:
            user = self.get(key)
            path = self._pictures.path("profiles", user["photo"]) if user and user["photo"] else None
            if path is None:
                raise NotFoundError("No photo.")
            return path, self._pictures.mimetype(user["photo"])

    # ------------------------------------------------------------------
    # The faculty roster (administrator)
    # ------------------------------------------------------------------
    def roster_overview(self):
        """Every person in the roster, and whether they have signed up."""
        with self._lock:
            rows = []
            for entry in self._roster.all():
                user = self._users.get(entry["employee_key"])
                status = (STATUS_NOT_SIGNED_UP if user is None
                          else STATUS_ACTIVE if user["is_active"] else STATUS_DISABLED)
                rows.append({
                    "employee_id": entry["employee_id"], "key": entry["employee_key"], "username": entry["employee_id"],
                    "full_name": entry["full_name"], "building": entry["building"], "status": status,
                    "position": entry["position"], "email": entry["email"],
                    "has_account": user is not None,
                    "has_photo": bool(user and user["photo"]), "photo_version": user["photo"] if user else "",
                })
            return rows

    def roster_add(self, actor, employee_id, full_name, building, position="", email=""):
        """Add one person. Leave employee_id empty and a short username is made from the name."""
        with self._lock:
            if self._users.contains(str(employee_id or "").strip().lower()):
                raise ConflictError("An account already uses that username.")
            entry = self._roster.add(employee_id, full_name, building, position, email, blocked=self._users.contains)
            self._audit.record(actor["username"], CATEGORY_ACCOUNT, "Added to roster", f"{entry['full_name']} ({entry['employee_id']})")
            return entry

    def roster_update(self, actor, employee_id, full_name, building, position, email):
        """Edit a person in the roster. Their email is where the sign up code goes, so it must be right."""
        with self._lock:
            if self._users.contains(str(employee_id or "").strip().lower()):
                raise ConflictError("This person already has an account. Change the email of the account instead.")
            entry = self._roster.update(employee_id, full_name, building, position, email)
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
