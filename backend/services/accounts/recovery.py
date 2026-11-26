"""Create account and Forgot password, both proved with a code that is sent by email.

  Create account   1. the person types their email and gets a code
                   2. they choose their name from the list, type the code and choose a password
                   Only people who are in the faculty roster have a name to choose, so strangers cannot sign up.
  Forgot password  1. the person types the email of their account and gets a code
                   2. they type the code and a new password
                   The answer of step 1 is always the same, so nobody can use it to find out who has an account.

The code rules (10 minutes, 5 tries, how often) are in accounts/codes.py. The sending is in mailer.py.
The accounts themselves are made and changed by AccountService. This file only connects the steps.
"""
from ...errors import ValidationError
from .email_check import clean_email
from .codes import CodeBook

SIGNUP = "signup"
RESET = "reset"
RESET_ANSWER = "If that email belongs to an account, a code was sent. Check your inbox."


class RecoveryService:
    def __init__(self, accounts, mailer, codes=None):
        self._accounts = accounts
        self._mailer = mailer
        self._codes = codes or CodeBook()

    # ---------------------------------------------------------------- Create account
    def people_to_choose(self):
        return self._accounts.unclaimed_people()

    def send_signup_code(self, email, computer):
        """Step 1. Sends the code. The email must not belong to an account yet."""
        email = clean_email(email)
        self._accounts.check_email_is_free(email)
        code = self._codes.issue(SIGNUP, email, computer)
        self._mailer.send(email, "Your Helpdesk sign up code", self._message(code, "create your Helpdesk account"))
        return {"message": f"A code was sent to {email}."}

    def sign_up(self, email, code, employee_id, password, confirm):
        """Step 2. Everything is checked first, and the code is used last, so a typing mistake does not waste it."""
        email = clean_email(email)
        self._accounts.check_signup(email, employee_id)
        self._accounts.check_new_password(password, confirm)
        self._codes.check(SIGNUP, email, code)
        return self._accounts.register_faculty(employee_id, password, confirm, email=email)

    # ---------------------------------------------------------------- Forgot password
    def send_reset_code(self, email, computer):
        """Step 1. Sends a code only if an active account uses this email, and answers the same either way."""
        email = clean_email(email)
        if self._accounts.account_for_email(email) is not None:
            code = self._codes.issue(RESET, email, computer)
            self._mailer.send(email, "Your Helpdesk password reset code", self._message(code, "reset your Helpdesk password"))
        return {"message": RESET_ANSWER}

    def reset_password(self, email, code, password, confirm):
        """Step 2."""
        email = clean_email(email)
        if self._accounts.account_for_email(email) is None:
            raise ValidationError("That code is not correct, or it has expired. Ask for a new code.")
        self._accounts.check_new_password(password, confirm)
        self._codes.check(RESET, email, code)
        return self._accounts.set_password_by_email(email, password, confirm)

    @staticmethod
    def _message(code, purpose):
        return (f"Your code to {purpose} is:\n\n    {code}\n\n"
                "It works for 10 minutes. If you did not ask for it, ignore this email: nothing changes.\n"
                "Never tell this code to anyone.\n")
