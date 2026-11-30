"""Login checks for the routes: who is logged in, and are they allowed here?"""
from functools import wraps

from flask import g, jsonify, session

from ..settings import ROLE_ADMIN, STAFF_ROLES


class Guards:
    """The decorators that protect the routes: login_required, staff_required and admin_required."""
    def __init__(self, accounts):
        self._accounts = accounts

    def current_user(self):
        """The logged-in account, or None. The cookie only holds the username key."""
        key = session.get("username")
        if not key:
            return None
        user = self._accounts.get(key)
        if user is None or not user["is_active"] or not user["approved"]:
            return None
        return self._accounts.public(user)

    def _require(self, roles):
        """Make a decorator that lets only the given roles through."""
        def decorator(view):
            """Wrap one view with the login and role check."""
            @wraps(view)
            def wrapper(*args, **kwargs):
                user = self.current_user()
                if user is None:
                    return jsonify({"error": "Please log in."}), 401
                if roles is not None and user["role"] not in roles:
                    return jsonify({"error": "You do not have access to this."}), 403
                g.user = user
                return view(*args, **kwargs)
            return wrapper
        return decorator

    def login_required(self, view):
        """Any logged-in account."""
        return self._require(None)(view)

    def staff_required(self, view):
        """Staff or administrator."""
        return self._require(STAFF_ROLES)(view)

    def admin_required(self, view):
        """Administrator only."""
        return self._require((ROLE_ADMIN,))(view)
