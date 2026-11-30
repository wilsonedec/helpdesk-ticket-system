"""Tickets in SQLite. Reads and writes only. No ticket rules here."""
from contextlib import closing

from .connection import connect, vacuum


class TicketDatabase:
    """Reads and writes the `tickets` table."""
    def __init__(self, db_path):
        self.db_path = db_path

    def load_tickets(self):
        with closing(connect(self.db_path)) as conn:
            rows = conn.execute("SELECT * FROM tickets ORDER BY seq").fetchall()
        return [dict(row) for row in rows]

    _INSERT = (
        "INSERT INTO tickets (id, seq, issue, reporter, building, room, priority, status, created_at, updated_at, "
        "created_by, handled_by, picture, is_sample) VALUES (:id, :seq, :issue, :reporter, :building, :room, :priority, :status, "
        ":created_at, :updated_at, :created_by, :handled_by, :picture, :is_sample)"
    )

    def insert_ticket(self, ticket):
        with closing(connect(self.db_path)) as conn:
            conn.execute(self._INSERT, ticket)
            conn.commit()

    def insert_many(self, tickets):
        """Save many tickets in one transaction (much faster than one by one)."""
        with closing(connect(self.db_path)) as conn:
            conn.executemany(self._INSERT, tickets)
            conn.commit()

    def update_state(self, ticket_id, status, updated_at, handled_by, priority):
        with closing(connect(self.db_path)) as conn:
            conn.execute(
                "UPDATE tickets SET status = ?, updated_at = ?, handled_by = ?, priority = ? WHERE id = ?",
                (status, updated_at, handled_by, priority, ticket_id),
            )
            conn.commit()

    def update_picture(self, ticket_id, filename):
        with closing(connect(self.db_path)) as conn:
            conn.execute("UPDATE tickets SET picture = ? WHERE id = ?", (filename, ticket_id))
            conn.commit()

    def delete_ticket(self, ticket_id):
        with closing(connect(self.db_path)) as conn:
            conn.execute("DELETE FROM tickets WHERE id = ?", (ticket_id,))
            conn.commit()

    def delete_samples(self):
        """Delete only the tickets that were loaded with \"Load sample tickets\", and their notes. Returns how many."""
        with closing(connect(self.db_path)) as conn:
            conn.execute("DELETE FROM ticket_notes WHERE ticket_id IN (SELECT id FROM tickets WHERE is_sample = 1)")
            cursor = conn.execute("DELETE FROM tickets WHERE is_sample = 1")
            conn.commit()
            return cursor.rowcount

    def clear(self):
        with closing(connect(self.db_path)) as conn:
            conn.execute("DELETE FROM tickets")
            conn.commit()

    def vacuum(self):
        vacuum(self.db_path)
