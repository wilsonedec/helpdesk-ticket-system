"""Audit trail in SQLite. Reads and writes only."""
from contextlib import closing

from .connection import connect

COLUMNS = "id, time, username, category, action, details"


class AuditDatabase:
    """Reads and writes the `audit_trail` table."""
    def __init__(self, db_path):
        self.db_path = db_path

    def insert(self, entry):
        """Returns the id of the new entry."""
        with closing(connect(self.db_path)) as conn:
            cursor = conn.execute(
                "INSERT INTO audit_trail (time, username, category, action, details) "
                "VALUES (:time, :username, :category, :action, :details)",
                entry,
            )
            conn.commit()
            return cursor.lastrowid

    def load_recent(self, category, limit):
        """The newest `limit` entries of one category, oldest first."""
        with closing(connect(self.db_path)) as conn:
            rows = conn.execute(
                f"SELECT {COLUMNS} FROM audit_trail WHERE category = ? ORDER BY id DESC LIMIT ?",
                (category, limit),
            ).fetchall()
        return [dict(row) for row in reversed(rows)]

    def feed(self, category, before_id, limit):
        """Entries older than `before_id`, newest first. Used by the scrolling Recent activity box."""
        with closing(connect(self.db_path)) as conn:
            rows = conn.execute(
                f"SELECT {COLUMNS} FROM audit_trail WHERE category = ? AND id < ? ORDER BY id DESC LIMIT ?",
                (category, before_id, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def search(self, category, text, limit):
        """Entries of one category whose details contain `text`, newest first."""
        with closing(connect(self.db_path)) as conn:
            rows = conn.execute(
                f"SELECT {COLUMNS} FROM audit_trail WHERE category = ? AND details LIKE ? ORDER BY id DESC LIMIT ?",
                (category, f"%{text}%", limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def count(self, category=None):
        with closing(connect(self.db_path)) as conn:
            if category is None:
                row = conn.execute("SELECT COUNT(*) AS n FROM audit_trail").fetchone()
            else:
                row = conn.execute("SELECT COUNT(*) AS n FROM audit_trail WHERE category = ?", (category,)).fetchone()
        return row["n"]

    def page(self, category, limit, offset):
        """Newest first."""
        query = f"SELECT {COLUMNS} FROM audit_trail"
        params = []
        if category is not None:
            query += " WHERE category = ?"
            params.append(category)
        query += " ORDER BY id DESC LIMIT ? OFFSET ?"
        params += [limit, offset]
        with closing(connect(self.db_path)) as conn:
            rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def delete_category(self, category):
        with closing(connect(self.db_path)) as conn:
            conn.execute("DELETE FROM audit_trail WHERE category = ?", (category,))
            conn.commit()
