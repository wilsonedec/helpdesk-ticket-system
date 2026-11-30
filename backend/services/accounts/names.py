"""Names of people: a first name and a last name, kept in separate parts.

The full name that people see is made from the two parts: "Maria Santos". There is no middle initial.
"""
import re

from ...errors import ValidationError
from ...settings import MAX_PART_LENGTH

NAME_PATTERN = re.compile(r"^[^\W\d_](?:[^\W\d_]|[ .'\-])*$")          # starts with a letter; then letters, spaces, dots, dashes, apostrophes


def make_full_name(first_name, last_name):
    """'Maria', 'Santos' -> 'Maria Santos'."""
    return " ".join(part for part in (first_name, last_name) if part)


def split_legacy(full_name):
    """Accounts and rosters of the first versions kept one full name. 'Maria Luisa Santos' -> ('Maria Luisa', 'Santos').

    A lone initial in the middle ('Maria S. Santos') is dropped, because there is no middle initial any more.
    """
    words = str(full_name or "").split()
    if len(words) < 2:
        return " ".join(words), ""
    last = words[-1]
    first = [word for word in words[:-1] if len(word.rstrip(".")) > 1] or words[:-1]
    return " ".join(first), last


def clean_part(text, label):
    """A first name or a last name: letters, with spaces, dots, dashes and apostrophes allowed inside."""
    text = " ".join(str(text or "").split())
    if not text:
        raise ValidationError(f"Enter the {label}.")
    if len(text) > MAX_PART_LENGTH or not NAME_PATTERN.match(text):
        raise ValidationError(f"The {label} must be letters only, up to {MAX_PART_LENGTH} characters (spaces, dots, dashes and apostrophes are fine).")
    return text
