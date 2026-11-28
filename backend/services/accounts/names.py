"""Names of people: a first name, a last name and (for the faculty roster only) a middle initial, kept in separate parts.

The full name that people see is made from the parts: "Maria S. Santos", or "Maria Santos" without a middle initial.
"""
import re

from ...errors import ValidationError
from ...settings import MAX_PART_LENGTH

NAME_PATTERN = re.compile(r"^[^\W\d_](?:[^\W\d_]|[ .'\-])*$")          # starts with a letter; then letters, spaces, dots, dashes, apostrophes


def make_full_name(first_name, middle_initial, last_name):
    """'Maria', 'S', 'Santos' -> 'Maria S. Santos'. The middle initial is left out when it is empty."""
    return " ".join(part for part in (first_name, f"{middle_initial}." if middle_initial else "", last_name) if part)


def split_legacy(full_name):
    """Accounts and rosters of the first versions kept one full name. 'Maria Santos' -> ('Maria', '', 'Santos')."""
    words = str(full_name or "").split()
    if len(words) < 2:
        return " ".join(words), "", ""
    middle = ""
    if len(words) >= 3 and len(words[-2].rstrip(".")) == 1:
        middle = words[-2].rstrip(".").upper()
        words = words[:-2] + words[-1:]
    return " ".join(words[:-1]), middle, words[-1]


def clean_part(text, label):
    """A first name or a last name: letters, with spaces, dots, dashes and apostrophes allowed inside."""
    text = " ".join(str(text or "").split())
    if not text:
        raise ValidationError(f"Enter the {label}.")
    if len(text) > MAX_PART_LENGTH or not NAME_PATTERN.match(text):
        raise ValidationError(f"The {label} must be letters only, up to {MAX_PART_LENGTH} characters (spaces, dots, dashes and apostrophes are fine).")
    return text


def clean_initial(text):
    """One letter. 'a' and 'A.' both give 'A'. A whole middle name (from a spreadsheet) is shortened to its first letter."""
    text = str(text or "").strip().rstrip(".").strip()
    if not text:
        return ""
    letter = text[0]
    if not letter.isalpha():
        raise ValidationError("The middle initial must be one letter.")
    return letter.upper()
