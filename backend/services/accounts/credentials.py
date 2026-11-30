"""Passwords and email addresses: change, reset, and the lookup used by Forgot password.

The password itself is never stored or shown. Only a salted hash is kept (see passwords.py), so nobody, including the
administrator, can read a password. The administrator can only set a new one.
"""
from ...errors import AuthError, NotFoundError, PermissionDenied
from ...settings import ROLE_ADMIN
from ..audit_trail import CATEGORY_ACCOUNT
from .email_check import clean_email
from .passwords import hash_password, verify_password


class CredentialsMixin:
    """Needs the shared state and checks of AccountCore (self._users, self._emails, self._check_password, ...)."""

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
        """A person changes their own password. They must give the current one first."""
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
            return user if user and user["is_active"] and user["approved"] else None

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
