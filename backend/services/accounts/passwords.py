"""Password hashing and the password rules.

The password itself is never saved. Only its hash is (PBKDF2 from Python's standard library),
so even someone who opens the database cannot read the passwords.
"""
import hashlib
import hmac
import os

from ...settings import PASSWORD_ITERATIONS, PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH


def hash_password(password, iterations=PASSWORD_ITERATIONS):
    """Hash with its own random salt. Format: pbkdf2_sha256$iterations$salt$hash"""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password, stored):
    """Is the password correct? compare_digest keeps the check time the same for right and wrong answers."""
    try:
        scheme, iterations, salt_hex, digest_hex = stored.split("$")
        iterations = int(iterations)
        salt = bytes.fromhex(salt_hex)
    except (ValueError, AttributeError):
        return False
    if scheme != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(digest.hex(), digest_hex)


def password_problems(password):
    """The rules that are not met yet, as short phrases. An empty list means the password is fine."""
    problems = []
    if len(password) < PASSWORD_MIN_LENGTH:
        problems.append(f"at least {PASSWORD_MIN_LENGTH} characters")
    if len(password) > PASSWORD_MAX_LENGTH:
        problems.append(f"no more than {PASSWORD_MAX_LENGTH} characters")
    if not any(c.isupper() for c in password):
        problems.append("one uppercase letter")
    if not any(c.islower() for c in password):
        problems.append("one lowercase letter")
    if not any(c.isdigit() for c in password):
        problems.append("one number")
    return problems
