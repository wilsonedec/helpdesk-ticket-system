"""Opening the SQLite database, and creating or updating its tables (the tables themselves are listed in schema.py)."""
import os
import sqlite3
from contextlib import closing

from .schema import ADDED_COLUMNS, TABLES


def connect(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_schema(db_path):
    """Create the tables that are missing, and add any column that an older version of the database did not have."""
    folder = os.path.dirname(db_path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with closing(connect(db_path)) as conn:
        for statement in TABLES:
            conn.execute(statement)
        for table, columns in ADDED_COLUMNS.items():
            existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
            for column, definition in columns.items():
                if column not in existing:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        # The first version called the people who send tickets "user". They are Faculty now.
        conn.execute("UPDATE users SET role = 'faculty' WHERE role = 'user'")
        conn.commit()


def vacuum(db_path):
    """Shrink the database file by removing the space left behind by deleted rows."""
    conn = sqlite3.connect(db_path, isolation_level=None)
    try:
        conn.execute("VACUUM")
    finally:
        conn.close()
