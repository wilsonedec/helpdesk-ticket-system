"""AccountService: the one object the routes use for everything about accounts.

It is built from small parts, one file each, so every file does one job and stays easy to read:

  core.py          the shared data (hash tables of accounts) and the checks every action needs
  lifecycle.py     Setup (the administrator), adding IT staff, disabling and enabling accounts
  signup.py        a faculty member asks for an account, and the administrator approves or rejects it
  login.py         logging in and out, and the lockout after too many wrong passwords
  credentials.py   passwords and email addresses: change, reset, and the lookup for Forgot password
  profile.py       a person's own name and picture
  roster_admin.py  the faculty roster as the administrator sees it

The faculty roster itself is in roster.py, and the emailed codes are in recovery.py and codes.py.
"""
from .core import AccountCore
from .credentials import CredentialsMixin
from .lifecycle import LifecycleMixin
from .login import LoginMixin
from .profile import ProfileMixin
from .roster_admin import RosterAdminMixin
from .signup import SignUpMixin


class AccountService(AccountCore, LifecycleMixin, SignUpMixin, LoginMixin, CredentialsMixin, ProfileMixin, RosterAdminMixin):
    """Every account action in one place. Each part is documented in its own file."""
