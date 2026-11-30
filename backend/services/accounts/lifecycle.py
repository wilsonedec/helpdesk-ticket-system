"""Creating accounts and switching them on or off: the first administrator, IT staff, and disabling or enabling an account.

These are the actions of the Setup page and of the administrator on the Users page. Faculty accounts are not made here:
they ask for one themselves (see signup.py).
"""
from ...errors import ConflictError, PermissionDenied
from ...settings import ROLE_ADMIN, ROLE_STAFF
from ..audit_trail import CATEGORY_ACCOUNT
from .email_check import clean_email


class LifecycleMixin:
    """Needs the shared state and checks of AccountCore (self._users, self._lock, self._create, ...)."""

    def setup_admin(self, first_name, last_name, username, password, confirm, email=""):
        """The one and only administrator. Only works while there are no accounts at all."""
        with self._lock:
            if self.has_users():
                raise ConflictError("Setup is already done. Please log in.")
            first_name, last_name = self._clean_names(first_name, last_name)
            username = self._clean_username(username)
            email = clean_email(email, required=False)
            password = self._check_password(password, confirm)
            user = self._create(first_name, last_name, username, password, ROLE_ADMIN, email=email)
            self._audit.record(username, CATEGORY_ACCOUNT, "Setup complete", "Administrator account created")
            return self.public(user)

    def create_staff(self, actor, first_name, last_name, username, password, confirm, email=""):
        """The administrator adds a member of the IT staff. With an email, they can use Forgot password."""
        with self._lock:
            first_name, last_name = self._clean_names(first_name, last_name)
            username = self._clean_username(username)
            email = clean_email(email, required=False)
            if email:
                self._check_email_free(email)
            password = self._check_password(password, confirm)
            user = self._create(first_name, last_name, username, password, ROLE_STAFF, email=email)
            self._audit.record(actor["username"], CATEGORY_ACCOUNT, "Created account", f"{username} as IT Staff")
            return self.public(user)

    def set_active(self, actor, key, is_active):
        """The administrator switches an account on or off. The administrator's own account cannot be switched off."""
        with self._lock:
            user = self._require(key)
            if user["role"] == ROLE_ADMIN:
                raise PermissionDenied("The administrator account cannot be disabled.")
            if not user["approved"]:
                raise ConflictError("This account is waiting for approval. Approve or reject it.")
            if user["is_active"] == is_active:
                raise ConflictError("The account is already " + ("active." if is_active else "disabled."))
            user["is_active"] = is_active
            self._db.update_active(user["username_key"], is_active)
            self._audit.record(actor["username"], CATEGORY_ACCOUNT,
                               "Enabled account" if is_active else "Disabled account", user["username"])
            return self.public(user)
