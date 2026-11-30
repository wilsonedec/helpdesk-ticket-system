"""Forgot the administrator password? Run this on the computer that runs the system:

    python -m backend.tools.reset_admin

There is only one administrator, so nobody else can reset the password from inside the program.
"""
import getpass

from database.account_database import AccountDatabase
from database.connection import init_schema

from ..services.accounts.passwords import hash_password, password_problems
from ..settings import ROLE_ADMIN, default_db_path


def reset_admin_password(db_path, new_password):
    """Set a new password for the administrator. Returns the administrator's username."""
    init_schema(db_path)
    database = AccountDatabase(db_path)
    admins = [u for u in database.load_users() if u["role"] == ROLE_ADMIN]
    if not admins:
        raise ValueError("There is no administrator yet. Start the program and use the Setup page.")
    problems = password_problems(new_password)
    if problems:
        raise ValueError("The password needs " + ", ".join(problems) + ".")
    admin = admins[0]
    database.update_password(admin["username_key"], hash_password(new_password))
    return admin["username"]


def main():
    """Ask for a new password and save it for the administrator."""
    print("Reset the administrator password.")
    password = getpass.getpass("New password: ")
    if password != getpass.getpass("Type it again: "):
        print("The two passwords do not match. Nothing was changed.")
        return
    try:
        username = reset_admin_password(default_db_path(), password)
    except ValueError as error:
        print(error)
        return
    print(f"Done. You can now log in as {username} with the new password.")


if __name__ == "__main__":
    main()
