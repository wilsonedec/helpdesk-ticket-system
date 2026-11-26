"""Checking an email address. Used by the roster, the accounts and the sign up and forgot password steps."""
import re

from ...errors import ValidationError
from ...settings import MAX_EMAIL_LENGTH

_PATTERN = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")


def clean_email(text, required=True):
    """The address in lower case, or a ValidationError. With required=False, an empty address is allowed and gives ''."""
    email = str(text or "").strip().lower()
    if not email and not required:
        return ""
    if not email:
        raise ValidationError("Enter your email address.")
    if len(email) > MAX_EMAIL_LENGTH or not _PATTERN.match(email):
        raise ValidationError("Enter a valid email address, for example name@gmail.com.")
    return email
