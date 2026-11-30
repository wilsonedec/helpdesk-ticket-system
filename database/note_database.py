"""Ticket notes in SQLite. Reads and writes only."""
from contextlib import closing

from .connection import connect


class NoteDatabase:
    """Reads and writes the `ticket_notes` table."""
    def __init__(self, db_path):
        self.db_path = db_path

    def add(self, ticket_id, author, text, created_at):
        """Returns the id of the new note."""
        with closing(connect(self.db_path)) as conn:
            cursor = conn.execute(
                "INSERT INTO ticket_notes (ticket_id, author, text, created_at) VALUES (?, ?, ?, ?)",
                (ticket_id, author, text, created_at),
            )
            conn.commit()
            return cursor.lastrowid

    def list(self, ticket_id):
        """Oldest note first."""
        with closing(connect(self.db_path)) as conn:
            rows = conn.execute(
                "SELECT id, author, text, created_at FROM ticket_notes WHERE ticket_id = ? ORDER BY id",
                (ticket_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_for_ticket(self, ticket_id):
        with closing(connect(self.db_path)) as conn:
            conn.execute("DELETE FROM ticket_notes WHERE ticket_id = ?", (ticket_id,))
            conn.commit()

    def clear(self):
        with closing(connect(self.db_path)) as conn:
            conn.execute("DELETE FROM ticket_notes")
            conn.commit()
