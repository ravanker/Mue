import sqlite3
from pathlib import Path

from day_planner.database import Database
from day_planner.db.connection import (
    DB_PATH,
    connect,
)
from day_planner.db.migrations import (
    initialize_schema,
)


def test_database_path():
    root = Path(__file__).resolve().parents[1]

    assert DB_PATH == root / "day_planner.db"


def test_connection():
    conn = connect(":memory:")

    try:
        assert conn.row_factory is sqlite3.Row

        enabled = conn.execute("PRAGMA foreign_keys").fetchone()[0]

        assert enabled == 1

    finally:
        conn.close()


def test_schema_version():
    conn = connect(":memory:")

    try:
        initialize_schema(conn, ":memory:")

        version = conn.execute("PRAGMA user_version").fetchone()[0]

        assert version == 4

    finally:
        conn.close()


def test_required_tables():
    conn = connect(":memory:")

    try:
        initialize_schema(conn, ":memory:")

        tables = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }

        required = {
            "todos",
            "events",
            "notes",
            "settings",
            "habits",
            "habit_logs",
            "event_exceptions",
            "habit_versions",
            "reminders",
            "task_templates",
            "notification_log",
        }

        assert required.issubset(tables)

    finally:
        conn.close()


def test_repeat_migration():
    conn = connect(":memory:")

    try:
        initialize_schema(conn, ":memory:")

        conn.execute(
            "INSERT INTO notes(title, content) VALUES (?, ?)",
            ("Test", "Content"),
        )
        conn.commit()

        initialize_schema(conn, ":memory:")

        count = conn.execute(
            "SELECT COUNT(*) FROM notes WHERE title = ?",
            ("Test",),
        ).fetchone()[0]

        assert count == 1

    finally:
        conn.close()


def test_upgrade_old_database(tmp_path):
    path = tmp_path / "legacy.db"

    with sqlite3.connect(path) as old:
        old.execute(
            "CREATE TABLE events ("
            "id INTEGER PRIMARY KEY, "
            "date TEXT NOT NULL, "
            "time TEXT NOT NULL, "
            "title TEXT NOT NULL, "
            "tag TEXT NOT NULL)"
        )
        old.execute(
            "INSERT INTO events VALUES (1, '2026-11-27', '10:00', 'Old event', 'Work')"
        )
    old.close()

    conn = connect(path)

    try:
        initialize_schema(conn, path)

        row = conn.execute("SELECT * FROM events WHERE id=1").fetchone()

        assert row["title"] == "Old event"
        assert row["duration"] == 60

        assert Path(str(path) + ".pre-v4.bak").is_file()

    finally:
        conn.close()


def test_database_initialization():
    db = Database(":memory:")

    try:
        assert db.undo_stack == []
        assert db.today() is not None

    finally:
        db.close()


def test_demo_seed():
    db = Database(":memory:")

    try:
        assert db.get_setting("demo_seeded") == "v2"
        assert len(db.get_todos()) == 12
        assert len(db.get_notes()) == 8
        assert len(db.get_habits()) == 6

    finally:
        db.close()


def test_seed_does_not_duplicate(tmp_path):
    path = tmp_path / "test.db"

    db = Database(path)

    try:
        notes_count = len(db.get_notes())
        tasks_count = len(db.get_todos())
        habits_count = len(db.get_habits())

    finally:
        db.close()

    db = Database(path)

    try:
        assert len(db.get_notes()) == notes_count
        assert len(db.get_todos()) == tasks_count
        assert len(db.get_habits()) == habits_count

    finally:
        db.close()


def test_seed_preserves_existing_data(tmp_path):
    path = tmp_path / "existing.db"
    conn = connect(path)

    try:
        initialize_schema(conn, path)

        conn.execute(
            "INSERT INTO notes(title, content) VALUES (?, ?)",
            ("User note", "Personal content"),
        )
        conn.commit()

    finally:
        conn.close()

    db = Database(path)

    try:
        notes = db.get_notes()

        assert len(notes) == 1
        assert notes[0]["title"] == "User note"
        assert db.get_setting("demo_seeded") == "existing"

    finally:
        db.close()
