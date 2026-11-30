"""The 6 digit codes that are sent by email, and the rules that keep them safe.

  - A code works once, for 10 minutes, and 5 wrong guesses cancel it.
  - Only the hash of a code is kept in memory, never the code itself.
  - Asking for a new code needs a short wait. One email address, and one computer, can only ask so many times an hour.

The waiting codes are kept in a hash table (purpose and email -> code). The ask limits use the same RateLimiter
as the lookups: a hash table that keeps the recent times for each key.
"""
import hashlib
import hmac
import secrets
import time

from ...data_structures import HashTable
from ...errors import TooManyAttempts, ValidationError
from ...settings import (
    CODE_LENGTH,
    CODE_MAX_TRIES,
    CODE_MINUTES,
    CODE_RESEND_SECONDS,
    CODE_SENDS_PER_COMPUTER,
    CODE_SENDS_PER_HOUR,
)
from .rate_limiter import RateLimiter

NOT_VALID = "That code is not correct, or it has expired. Ask for a new code."


class CodeBook:
    """The waiting 6 digit codes. `issue` makes a code and `check` uses it up."""
    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._waiting = HashTable()                                   # "purpose:email" -> {salt, hash, expires, tries, sent}
        self._by_email = RateLimiter(CODE_SENDS_PER_HOUR, 3600, clock)
        self._by_computer = RateLimiter(CODE_SENDS_PER_COMPUTER, 3600, clock)

    @staticmethod
    def _digest(salt, code):
        return hashlib.sha256((salt + code).encode("utf-8")).hexdigest()

    def issue(self, purpose, email, computer):
        """Make a new code for this email and return it (to be emailed). Raises TooManyAttempts when asked too often."""
        key = f"{purpose}:{email}"
        now = self._clock()
        old = self._waiting.get(key)
        if old and now - old["sent"] < CODE_RESEND_SECONDS:
            wait = int(CODE_RESEND_SECONDS - (now - old["sent"])) + 1
            raise TooManyAttempts(f"Please wait {wait} seconds before asking for another code.")
        if not self._by_computer.allow(computer) or not self._by_email.allow(email):
            raise TooManyAttempts("Too many codes were asked. Please try again in an hour.")

        code = "".join(str(secrets.randbelow(10)) for _ in range(CODE_LENGTH))
        salt = secrets.token_hex(8)
        self._waiting.put(key, {"salt": salt, "hash": self._digest(salt, code), "expires": now + CODE_MINUTES * 60,
                                "tries": 0, "sent": now})
        return code

    def check(self, purpose, email, code):
        """True when the code is right (and it is used up). Otherwise a ValidationError, with the same words every time."""
        key = f"{purpose}:{email}"
        entry = self._waiting.get(key)
        if entry is None or entry["expires"] < self._clock():
            self._waiting.remove(key)
            raise ValidationError(NOT_VALID)
        entry["tries"] += 1
        if not hmac.compare_digest(self._digest(entry["salt"], str(code or "").strip()), entry["hash"]):
            if entry["tries"] >= CODE_MAX_TRIES:
                self._waiting.remove(key)
            raise ValidationError(NOT_VALID)
        self._waiting.remove(key)
        return True
