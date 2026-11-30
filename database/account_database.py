"""Accounts in SQLite. Reads and writes only. No account rules here."""
from contextlib import closing

from .connection import connect


class AccountDatabase:
    """Reads and writes the `users` table."""
    def __init__(self, db_path):
        self.db_path = db_path

    def load_users(self):
        with closing(connect(self.db_path)) as conn:
            rows = conn.execute("SELECT * FROM users ORDER BY id").fetchall()
        return [dict(row) for row in rows]

    def insert_user(self, user):
        """Returns the id of the new user."""
        with closing(connect(self.db_path)) as conn:
            cursor = conn.execute(
                "INSERT INTO users (username, username_key, full_name, role, is_active, password_hash, created_at, "
                "building, photo, email, approved, first_name, last_name) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (user["username"], user["username_key"], user["full_name"], user["role"],
                 1 if user["is_active"] else 0, user["password_hash"], user["created_at"],
                 user["building"], user["photo"], user["email"], 1 if user["approved"] else 0,
                 user["first_name"], user["last_name"]),
            )
            conn.commit()
            return cursor.lastrowid

    def update_approved(self, username_key, approved):
        self._update("approved", 1 if approved else 0, username_key)

    def delete_user(self, username_key):
        """Used when the administrator rejects a request for an account."""
        with closing(connect(self.db_path)) as conn:
            conn.execute("DELETE FROM users WHERE username_key = ?", (username_key,))
            conn.commit()

    def update_active(self, username_key, is_active):
        self._update("is_active", 1 if is_active else 0, username_key)

    def update_password(self, username_key, password_hash):
        self._update("password_hash", password_hash, username_key)

    def update_name(self, username_key, first_name, last_name, full_name):
        with closing(connect(self.db_path)) as conn:
            conn.execute("UPDATE users SET first_name = ?, last_name = ?, full_name = ? WHERE username_key = ?",
                         (first_name, last_name, full_name, username_key))
            conn.commit()

    def update_email(self, username_key, email):
        self._update("email", email, username_key)

    def update_photo(self, username_key, filename):
        self._update("photo", filename, username_key)

    def _update(self, column, value, username_key):
        with closing(connect(self.db_path)) as conn:
            conn.execute(f"UPDATE users SET {column} = ? WHERE username_key = ?", (value, username_key))
            conn.commit()

    def get_setting(self, key):
        with closing(connect(self.db_path)) as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

    def set_setting(self, key, value):
        with closing(connect(self.db_path)) as conn:
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
            conn.commit()
