"""Create account and Forgot password, both proved with a code that is sent by email.

  Create account   1. the person types their employee ID (the first name and last name are filled in from the roster,
                      and can be corrected) and their email, and gets a code
                   2. they type the code and choose a password
                   3. the request waits for the administrator. When it is approved, the person gets an email and can log in.
                   Only people who are in the faculty roster can ask, so strangers cannot sign up.
  Forgot password  1. the person types the email of their account and gets a code
                   2. they type the code and a new password
                   The answer of step 1 is always the same, so nobody can use it to find out who has an account.

The code rules (10 minutes, 5 tries, how often) are in accounts/codes.py. The sending is in mailer.py and the wording of
the emails is in emails.py. The accounts themselves are made and changed by AccountService. This file only connects the steps.
"""
from ...errors import ServiceError, TooManyAttempts, ValidationError
from ...settings import LOOKUP_LIMIT, LOOKUP_SECONDS
from .. import emails
from .codes import CodeBook
from .email_check import clean_email
from .rate_limiter import RateLimiter

SIGNUP = "signup"
RESET = "reset"
RESET_ANSWER = "If that email belongs to an account, a code was sent. Check your inbox."


class RecoveryService:
    """Connects the steps of Create account and Forgot password: the checks, the code and the email."""
    def __init__(self, accounts, mailer, codes=None):
        self._accounts = accounts
        self._mailer = mailer
        self._codes = codes or CodeBook()
        self._lookups = RateLimiter(LOOKUP_LIMIT, LOOKUP_SECONDS)         # so nobody can try every employee ID

    def _send(self, to, message):
        subject, text, html = message
        self._mailer.send(to, subject, text, html)

    # ---------------------------------------------------------------- Create account
    def lookup(self, employee_id, computer):
        """The Create account page asks this while the person types their employee ID. It gives back the name to fill in."""
        if not self._lookups.allow(computer):
            raise TooManyAttempts("Too many checks. Please wait a minute and try again.")
        return self._accounts.lookup_employee(employee_id)

    def send_signup_code(self, email, employee_id, computer):
        """Step 1. Sends the code. The employee ID must be in the roster, and neither it nor the email may have an account yet."""
        email = clean_email(email)
        person = self._accounts.check_signup(email, employee_id)
        code = self._codes.issue(SIGNUP, email, computer)
        self._send(email, emails.signup_code(person["full_name"], code))
        return {"message": f"A code was sent to {email}."}

    def sign_up(self, email, code, employee_id, first_name, last_name, password, confirm):
        """Step 2. Everything is checked first, and the code is used last, so a typing mistake does not waste it.

        The person can fix their first name and last name here (the administrator may have typed them wrong).
        The account is made, but it waits for the administrator. The person gets an email that says so.
        """
        email = clean_email(email)
        self._accounts.check_signup(email, employee_id)
        self._accounts.check_new_password(password, confirm)
        self._codes.check(SIGNUP, email, code)
        user = self._accounts.register_faculty(employee_id, first_name, last_name, password, confirm, email=email)
        try:
            self._send(email, emails.request_received(user["full_name"], user["username"]))
        except ServiceError:
            pass                                    # the request is saved. A missing "we received it" email is not a reason to fail
        return user

    # ---------------------------------------------------------------- Forgot password
    def send_reset_code(self, email, computer):
        """Step 1. Sends a code only if an active account uses this email, and answers the same either way."""
        email = clean_email(email)
        account = self._accounts.account_for_email(email)
        if account is not None:
            code = self._codes.issue(RESET, email, computer)
            self._send(email, emails.reset_code(account["full_name"], code))
        return {"message": RESET_ANSWER}

    def reset_password(self, email, code, password, confirm):
        """Step 2."""
        email = clean_email(email)
        if self._accounts.account_for_email(email) is None:
            raise ValidationError("That code is not correct, or it has expired. Ask for a new code.")
        self._accounts.check_new_password(password, confirm)
        self._codes.check(RESET, email, code)
        return self._accounts.set_password_by_email(email, password, confirm)
