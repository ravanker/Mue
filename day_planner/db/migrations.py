"""SQLite schema creation and migrations."""

import sqlite3
from pathlib import Path


def create_tables(conn: sqlite3.Connection) -> None:
    conn.executescript("""
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                title TEXT NOT NULL,
                tag TEXT NOT NULL,
                recurrence TEXT DEFAULT NULL,
                recurrence_end TEXT DEFAULT NULL
            );

            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT DEFAULT '',
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            );

            CREATE TABLE IF NOT EXISTS habits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                color TEXT NOT NULL DEFAULT '#60A5FA',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                archived INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS habit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                habit_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                UNIQUE(habit_id, date),
                FOREIGN KEY (habit_id) REFERENCES habits(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_events_date ON events(date);
            CREATE INDEX IF NOT EXISTS idx_notes_updated ON notes(updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_habit_logs_date ON habit_logs(date);
            CREATE INDEX IF NOT EXISTS idx_habit_logs_habit ON habit_logs(habit_id);
        """)
    conn.commit()


def migrate(conn: sqlite3.Connection) -> None:
    cols = {r[1] for r in conn.execute("PRAGMA table_info(events)").fetchall()}

    if "recurrence" not in cols:
        conn.execute("ALTER TABLE events ADD COLUMN recurrence TEXT DEFAULT NULL")

    if "recurrence_end" not in cols:
        conn.execute("ALTER TABLE events ADD COLUMN recurrence_end TEXT DEFAULT NULL")

    for name, definition in (
        ("duration", "INTEGER NOT NULL DEFAULT 60"),
        ("location", "TEXT NOT NULL DEFAULT ''"),
        ("description", "TEXT NOT NULL DEFAULT ''"),
    ):
        if name not in cols:
            conn.execute(f"ALTER TABLE events ADD COLUMN {name} {definition}")

    conn.commit()


def backup_before_migration(
    conn: sqlite3.Connection,
    path: str | Path,
) -> None:

    if str(path) == ":memory:":
        return

    version = conn.execute("PRAGMA user_version").fetchone()[0]

    if (
        version < 4
        and conn.execute("SELECT 1 FROM sqlite_master WHERE type='table'").fetchone()
    ):
        target = Path(str(path) + ".pre-v4.bak")

        if not target.exists():
            backup = sqlite3.connect(target)

            try:
                conn.backup(backup)
            finally:
                backup.close()


def upgrade_schema(conn: sqlite3.Connection) -> None:
    additions = {
        "todos": {
            "due_date": "TEXT",
            "due_at": "TEXT",
            "priority": "INTEGER NOT NULL DEFAULT 0",
            "category": "TEXT DEFAULT 'Personal'",
            "parent_id": "INTEGER REFERENCES todos(id)",
            "repeat": "TEXT DEFAULT ''",
            "source_id": "INTEGER",
            "template_id": "INTEGER",
            "occurrence_date": "TEXT",
            "completed_at": "TEXT",
            "deleted_at": "TEXT",
        },
        "events": {"deleted_at": "TEXT", "reminder_minutes": "INTEGER"},
        "notes": {"deleted_at": "TEXT"},
        "habits": {
            "schedule_kind": "TEXT DEFAULT 'daily'",
            "weekdays": "TEXT DEFAULT '[0,1,2,3,4,5,6]'",
            "quota": "INTEGER DEFAULT 3",
            "target": "REAL DEFAULT 1",
            "unit": "TEXT DEFAULT ''",
            "paused_until": "TEXT",
            "reminder_time": "TEXT",
            "deleted_at": "TEXT",
        },
        "habit_logs": {
            "value": "REAL NOT NULL DEFAULT 1",
            "target_snapshot": "REAL NOT NULL DEFAULT 1",
        },
    }
    with conn:
        for table, fields in additions.items():
            existing = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
            for key, typ in fields.items():
                if key not in existing:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {key} {typ}")
        schema = """
            CREATE UNIQUE INDEX IF NOT EXISTS task_instance ON todos(source_id,due_date);
            CREATE TABLE IF NOT EXISTS event_exceptions(series_id INTEGER REFERENCES events(id) ON DELETE CASCADE, original_date TEXT, payload TEXT, cancelled INTEGER DEFAULT 0, PRIMARY KEY(series_id,original_date));
            CREATE TABLE IF NOT EXISTS habit_versions(habit_id INTEGER REFERENCES habits(id) ON DELETE CASCADE, effective_date TEXT, payload TEXT, PRIMARY KEY(habit_id,effective_date));
            CREATE TABLE IF NOT EXISTS reminders(id INTEGER PRIMARY KEY, entity TEXT, entity_id INTEGER, occurrence TEXT, due_utc TEXT, title TEXT, state TEXT DEFAULT 'pending', claimed_at TEXT, UNIQUE(entity,entity_id,occurrence));
            CREATE INDEX IF NOT EXISTS reminders_due ON reminders(state,due_utc);
            CREATE TABLE IF NOT EXISTS task_templates(id INTEGER PRIMARY KEY, title TEXT, start_date TEXT, repeat TEXT, priority INTEGER, category TEXT, local_time TEXT, active INTEGER DEFAULT 1);
            CREATE UNIQUE INDEX IF NOT EXISTS task_template_day ON todos(template_id,occurrence_date);
            CREATE TABLE IF NOT EXISTS notification_log(id INTEGER PRIMARY KEY, reminder_id INTEGER, at_utc TEXT, result TEXT, message TEXT);
            PRAGMA user_version=4;
        """
        for statement in schema.split(";"):
            if statement.strip():
                conn.execute(statement)


def initialize_schema(
    conn: sqlite3.Connection,
    path: str | Path,
) -> None:

    backup_before_migration(conn, path)
    create_tables(conn)
    migrate(conn)
    upgrade_schema(conn)
