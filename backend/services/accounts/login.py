"""Logging in and out, with a temporary lockout after too many wrong passwords.

The answer to a wrong username and to a wrong password is the same, and it takes the same time, so nobody can find out
which usernames exist.
"""
from ...errors import AuthError, TooManyAttempts
from ...settings import LOCKOUT_SECONDS, MAX_FAILED_LOGINS
from ..audit_trail import CATEGORY_ACCOUNT
from .core import NOT_APPROVED_YET
from .passwords import verify_password


class LoginMixin:
    """Needs the shared state of AccountCore (self._users, self._failed, self._dummy_hash, ...)."""

    def _check_lockout(self, key):
        entry = self._failed.get(key)
        if entry and entry["until"] > self._clock():
            seconds = int(entry["until"] - self._clock()) + 1
            raise TooManyAttempts(f"Too many wrong attempts. Try again in {seconds} seconds.")

    def _count_failure(self, key):
        """Count a wrong password for this username. Too many wrong ones start the lockout."""
        now = self._clock()
        entry = self._failed.get(key) or {"count": 0, "until": 0.0}
        if entry["until"] and entry["until"] <= now:
            entry = {"count": 0, "until": 0.0}
        entry["count"] += 1
        if entry["count"] >= MAX_FAILED_LOGINS:
            entry = {"count": 0, "until": now + LOCKOUT_SECONDS}
        self._failed.put(key, entry)

    def login(self, username, password):
        """Check the username (or email) and the password, and give back the account. Every kind of failure gets a similar answer."""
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
            if not user["approved"]:
                self._audit.record(user["username"], CATEGORY_ACCOUNT, "Failed login", "Account is waiting for approval")
                raise AuthError(NOT_APPROVED_YET)
            self._failed.remove(key)
            self._audit.record(user["username"], CATEGORY_ACCOUNT, "Logged in")
            return self.public(user)

    def logout(self, actor):
        self._audit.record(actor["username"], CATEGORY_ACCOUNT, "Logged out")
