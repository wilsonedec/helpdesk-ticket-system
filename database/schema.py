"""The shape of the database: every table and column. Change the database here, and only here."""

TABLES = [
    """CREATE TABLE IF NOT EXISTS tickets (
        id TEXT PRIMARY KEY,
        seq INTEGER NOT NULL,
        issue TEXT NOT NULL,
        reporter TEXT NOT NULL,
        building TEXT NOT NULL DEFAULT '',
        room TEXT NOT NULL DEFAULT '',
        priority INTEGER NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        created_by TEXT NOT NULL DEFAULT '',
        handled_by TEXT NOT NULL DEFAULT '',
        picture TEXT NOT NULL DEFAULT '',
        is_sample INTEGER NOT NULL DEFAULT 0
    )""",
    """CREATE TABLE IF NOT EXISTS ticket_notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_id TEXT NOT NULL,
        author TEXT NOT NULL,
        text TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_notes_ticket ON ticket_notes (ticket_id)",
    """CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        username_key TEXT NOT NULL UNIQUE,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL,
        is_active INTEGER NOT NULL DEFAULT 1,
        password_hash TEXT NOT NULL,
        created_at TEXT NOT NULL,
        building TEXT NOT NULL DEFAULT '',
        photo TEXT NOT NULL DEFAULT '',
        email TEXT NOT NULL DEFAULT '',
        approved INTEGER NOT NULL DEFAULT 1,
        first_name TEXT NOT NULL DEFAULT '',
        middle_initial TEXT NOT NULL DEFAULT '',
        last_name TEXT NOT NULL DEFAULT ''
    )""",
    """CREATE TABLE IF NOT EXISTS roster (
        employee_key TEXT PRIMARY KEY,
        employee_id TEXT NOT NULL,
        full_name TEXT NOT NULL,
        first_name TEXT NOT NULL DEFAULT '',
        middle_initial TEXT NOT NULL DEFAULT '',
        last_name TEXT NOT NULL DEFAULT '',
        building TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        position TEXT NOT NULL DEFAULT '',
        email TEXT NOT NULL DEFAULT ''
    )""",
    """CREATE TABLE IF NOT EXISTS audit_trail (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        time TEXT NOT NULL,
        username TEXT NOT NULL,
        category TEXT NOT NULL,
        action TEXT NOT NULL,
        details TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_audit_category ON audit_trail (category, id)",
    """CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )""",
]

# Columns added after the first versions. They are added when missing, so an older helpdesk.db keeps working.
ADDED_COLUMNS = {
    "tickets": {
        "created_by": "TEXT NOT NULL DEFAULT ''",
        "handled_by": "TEXT NOT NULL DEFAULT ''",
        "building": "TEXT NOT NULL DEFAULT ''",
        "room": "TEXT NOT NULL DEFAULT ''",
        "picture": "TEXT NOT NULL DEFAULT ''",
        "is_sample": "INTEGER NOT NULL DEFAULT 0",
    },
    "users": {
        "building": "TEXT NOT NULL DEFAULT ''",
        "photo": "TEXT NOT NULL DEFAULT ''",
        "email": "TEXT NOT NULL DEFAULT ''",
        "approved": "INTEGER NOT NULL DEFAULT 1",          # 0 while a new faculty account waits for the administrator
        "first_name": "TEXT NOT NULL DEFAULT ''",
        "middle_initial": "TEXT NOT NULL DEFAULT ''",
        "last_name": "TEXT NOT NULL DEFAULT ''",
    },
    "roster": {
        "position": "TEXT NOT NULL DEFAULT ''",
        "email": "TEXT NOT NULL DEFAULT ''",
        "first_name": "TEXT NOT NULL DEFAULT ''",
        "middle_initial": "TEXT NOT NULL DEFAULT ''",
        "last_name": "TEXT NOT NULL DEFAULT ''",
    },
}
