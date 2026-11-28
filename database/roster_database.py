"""The faculty roster in SQLite. Reads and writes only."""
from contextlib import closing

from .connection import connect


class RosterDatabase:
    def __init__(self, db_path):
        self.db_path = db_path

    def load_all(self):
        with closing(connect(self.db_path)) as conn:
            rows = conn.execute("SELECT * FROM roster ORDER BY employee_key").fetchall()
        return [dict(row) for row in rows]

    _INSERT = ("INSERT INTO roster (employee_key, employee_id, full_name, first_name, middle_initial, last_name, "
               "building, created_at, position, email) "
               "VALUES (:employee_key, :employee_id, :full_name, :first_name, :middle_initial, :last_name, "
               ":building, :created_at, :position, :email)")

    def insert(self, entry):
        with closing(connect(self.db_path)) as conn:
            conn.execute(self._INSERT, entry)
            conn.commit()

    def insert_many(self, entries):
        with closing(connect(self.db_path)) as conn:
            conn.executemany(self._INSERT, entries)
            conn.commit()

    def update(self, entry):
        """Save the details of a person that can be edited."""
        with closing(connect(self.db_path)) as conn:
            conn.execute("UPDATE roster SET full_name = ?, first_name = ?, middle_initial = ?, last_name = ?, "
                         "building = ?, position = ?, email = ? WHERE employee_key = ?",
                         (entry["full_name"], entry["first_name"], entry["middle_initial"], entry["last_name"],
                          entry["building"], entry["position"], entry["email"], entry["employee_key"]))
            conn.commit()

    def delete(self, employee_key):
        with closing(connect(self.db_path)) as conn:
            conn.execute("DELETE FROM roster WHERE employee_key = ?", (employee_key,))
            conn.commit()
