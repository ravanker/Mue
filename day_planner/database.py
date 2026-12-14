"""SQLite database API, CRUD operations and undo history."""

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .event_data import EventsRepository
from .habit_data import HabitsRepository
from .schema import DB_PATH, connect, initialize_schema, seed_if_empty
from .task_data import TasksRepository


@dataclass
class DeleteEntry:
    table: str
    rows: list[tuple[int, str | None, int | None]]


@dataclass
class SnapshotEntry:
    table: str
    rows: list[dict[str, Any]]
    where: str
    params: Any


class UndoManager:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.stack: list[DeleteEntry | SnapshotEntry] = []

    def soft_delete(self, table, rid):
        if table not in ("todos", "notes", "events", "habits"):
            raise ValueError(f"Unknown table: {table}")

        ids = [rid]

        if table == "todos":
            for parent in ids:
                ids.extend(
                    r[0]
                    for r in self.conn.execute(
                        "SELECT id FROM todos WHERE parent_id=? AND deleted_at IS NULL",
                        (parent,),
                    )
                    if r[0] not in ids
                )

        old = []

        with self.conn:
            for i in ids:
                row = self.conn.execute(
                    f"SELECT * FROM {table} WHERE id=?",
                    (i,),
                ).fetchone()

                if row:
                    old.append(
                        (
                            i,
                            row["deleted_at"],
                            row["archived"] if table == "habits" else None,
                        )
                    )

                self.conn.execute(
                    f"UPDATE {table} SET deleted_at=?"
                    + (",archived=1" if table == "habits" else "")
                    + " WHERE id=?",
                    (
                        datetime.now(timezone.utc).isoformat(),
                        i,
                    ),
                )

        self.stack.append(DeleteEntry(table, old))

    def snapshot(self, table, where, params):
        if table not in ("events", "event_exceptions"):
            raise ValueError(f"Unknown table: {table}")

        rows = [
            dict(row)
            for row in self.conn.execute(
                f"SELECT * FROM {table} WHERE " + where,
                params,
            )
        ]

        self.stack.append(SnapshotEntry(table, rows, where, params))

    def undo(self) -> bool:
        if not self.stack:
            return False

        entry = self.stack[-1]

        if isinstance(entry, SnapshotEntry):
            self._restore_snapshot(entry)
        else:
            self._restore_deleted(entry)

        self.stack.pop()

        return True

    def _restore_deleted(self, entry: DeleteEntry):
        with self.conn:
            for rid, deleted, archived in entry.rows:
                self.conn.execute(
                    f"UPDATE {entry.table} SET deleted_at=? WHERE id=?",
                    (deleted, rid),
                )

                if entry.table == "habits":
                    self.conn.execute(
                        "UPDATE habits SET archived=? WHERE id=?",
                        (archived, rid),
                    )

    def _restore_snapshot(self, entry: SnapshotEntry):
        with self.conn:
            if entry.table == "events":
                for row in entry.rows:
                    values = {k: v for k, v in row.items() if k != "id"}

                    self.conn.execute(
                        "UPDATE events SET " + ",".join(k + "=?" for k in values) + " WHERE id=?",
                        (*values.values(), row["id"]),
                    )

                return

            self.conn.execute(
                f"DELETE FROM {entry.table} WHERE " + entry.where,
                entry.params,
            )

            for row in entry.rows:
                self.conn.execute(
                    f"INSERT INTO {entry.table}("
                    + ",".join(row)
                    + ") VALUES ("
                    + ",".join("?" for _ in row)
                    + ")",
                    tuple(row.values()),
                )


class Database:
    def __init__(self, path: str | Path = DB_PATH):
        self.path = path
        self.conn = connect(path)

        try:
            initialize_schema(self.conn, self.path)

            self.undo_manager = UndoManager(self.conn)

            self.tasks = TasksRepository(
                self.conn,
                self.today,
                self.get_setting,
            )

            self.events = EventsRepository(
                self.conn,
                self.snapshot,
            )

            self.habits = HabitsRepository(
                self.conn,
                self.today,
            )

            seed_if_empty(self)
            self.ensure_task_occurrences()

        except Exception:
            self.conn.close()
            raise

    # ── settings ────────────────────────────────

    def get_setting(self, key, default=None):
        row = self.conn.execute(
            "SELECT value FROM settings WHERE key = ?",
            (key,),
        ).fetchone()

        return row["value"] if row else default

    def set_setting(self, key, value):
        self.conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            (key, value),
        )

        self.conn.commit()

    # ── todos ───────────────────────────────────
    def get_todos(self):
        return self.tasks.get_todos()

    def todo_stats(self):
        return self.tasks.todo_stats()

    # ── events helpers ──────────────────────────
    @staticmethod
    def _occurs_on(event, target: date) -> bool:
        return EventsRepository._occurs_on(event, target)

    @staticmethod
    def _matches_filters(row, tag_filter, query: str) -> bool:
        return EventsRepository._matches_filters(row, tag_filter, query)

    def _all_events(self):
        return self.events._all_events()

    def get_events_for_month(self, year, month, tag_filter=None):
        return self.events.get_events_for_month(year, month, tag_filter)

    def add_event(
        self,
        date,
        time,
        title,
        tag,
        recurrence=None,
        recurrence_end=None,
        duration=60,
        location="",
        description="",
    ):
        return self.events.add_event(
            date, time, title, tag, recurrence, recurrence_end, duration, location, description
        )

    def update_event(
        self,
        event_id,
        date,
        time,
        title,
        tag,
        recurrence=None,
        recurrence_end=None,
        duration=60,
        location="",
        description="",
    ):
        return self.events.update_event(
            event_id,
            date,
            time,
            title,
            tag,
            recurrence,
            recurrence_end,
            duration,
            location,
            description,
        )

    def event_stats_for_range(self, start_str, end_str):
        return self.events.event_stats_for_range(start_str, end_str)

    # ── notes ───────────────────────────────────

    def get_notes(self, query=""):
        if query:
            q = f"%{query}%"

            return self.conn.execute(
                """
                SELECT id, title, content, updated_at
                FROM notes
                WHERE deleted_at IS NULL
                    AND (title LIKE ? OR content LIKE ?)
                ORDER BY updated_at DESC
                """,
                (q, q),
            ).fetchall()

        return self.conn.execute(
            """
            SELECT id, title, content, updated_at
            FROM notes
            WHERE deleted_at IS NULL
            ORDER BY updated_at DESC
            """
        ).fetchall()

    def get_note(self, note_id):
        return self.conn.execute(
            """
            SELECT id, title, content, updated_at
            FROM notes
            WHERE deleted_at IS NULL AND id = ?
            """,
            (note_id,),
        ).fetchone()

    def add_note(self, title="New note", content=""):
        now = datetime.now().isoformat()

        cur = self.conn.execute(
            """
            INSERT INTO notes (title, content, updated_at)
            VALUES (?, ?, ?)
            """,
            (title, content, now),
        )

        self.conn.commit()

        return cur.lastrowid

    def update_note(self, note_id, title, content):
        now = datetime.now().isoformat()

        self.conn.execute(
            """
            UPDATE notes
            SET title = ?, content = ?, updated_at = ?
            WHERE id = ?
            """,
            (title, content, now, note_id),
        )

        self.conn.commit()

    # ── habits ──────────────────────────────────
    def get_habits(self, include_archived=False):
        return self.habits.get_habits(include_archived)

    def add_habit(self, title, color="#60A5FA"):
        return self.habits.add_habit(title, color)

    def update_habit(self, habit_id, title, color):
        return self.habits.update_habit(habit_id, title, color)

    def get_habit_completion_rate(self, habit_id, days=30):
        return self.habits.get_habit_completion_rate(habit_id, days)

    def close(self):
        self.conn.close()

    def add_todo(self, text, **fields):
        return self.tasks.add_todo(text, **fields)

    def update_todo(self, tid, text, **fields):
        return self.tasks.update_todo(tid, text, **fields)

    def toggle_todo(self, tid, done):
        return self.tasks.toggle_todo(tid, done)

    def save_task_template(self, tid):
        return self.tasks.save_task_template(tid)

    def ensure_task_occurrences(self, start=None, end=None):
        return self.tasks.ensure_task_occurrences(start, end)

    def get_events_for_date(self, ds, tag_filter=None, query=""):
        return self.events.get_events_for_date(ds, tag_filter, query)

    def get_events_in_range(self, start_str, end_str, tag_filter=None):
        return self.events.get_events_in_range(start_str, end_str, tag_filter)

    def get_event_tags_for_month(self, year, month, tag_filter=None):
        return self.events.get_event_tags_for_month(year, month, tag_filter)

    def set_exception(self, sid, original, payload=None, cancelled=False):
        return self.events.set_exception(sid, original, payload, cancelled)

    def conflicts(self, ds, clock, duration, exclude=None):
        return self.events.conflicts(ds, clock, duration, exclude)

    def configure_habit(self, hid, **fields):
        return self.habits.configure_habit(hid, **fields)

    def habit_config(self, hid, ds):
        return self.habits.habit_config(hid, ds)

    def habit_due(self, hid, ds):
        return self.habits.habit_due(hid, ds)

    def set_habit_value(self, hid, ds, value):
        return self.habits.set_habit_value(hid, ds, value)

    def is_habit_done(self, hid, ds):
        return self.habits.is_habit_done(hid, ds)

    def toggle_habit(self, hid, ds):
        return self.habits.toggle_habit(hid, ds)

    def get_habit_logs_for_range(self, start, end):
        return self.habits.get_habit_logs_for_range(start, end)

    def get_habit_streak(self, hid, up_to=None):
        return self.habits.get_habit_streak(hid, up_to)

    def habit_week_count(self, hid, day=None):
        return self.habits.habit_week_count(hid, day)

    def get_event_base_date(self, event_id):
        return self.events.get_base_date(event_id)

    def set_event_reminder(self, event_id, minutes):
        self.events.set_reminder(event_id, minutes)

    def resolve_event_date(self, event_id, ds):
        return self.events.resolve_occurrence_date(event_id, ds)

    def is_event_active(self, event_id):
        return self.events.is_active(event_id)

    def get_habit_log(self, hid, ds):
        return self.habits.get_log(hid, ds)

    def get_missed_reminders(self, limit=50):
        return self.conn.execute(
            """
            SELECT title, due_utc
            FROM reminders
            WHERE state='missed'
            ORDER BY due_utc DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    @property
    def undo_stack(self):
        return self.undo_manager.stack

    def now(self):
        return datetime.now(
            ZoneInfo(
                self.get_setting(
                    "timezone",
                    "Asia/Vladivostok",
                )
            )
        )

    def today(self):
        return self.now().date()

    def soft_delete(self, table, rid):
        self.undo_manager.soft_delete(table, rid)

    def undo_delete(self):
        return self.undo_manager.undo()

    def delete_todo(self, rid):
        self.soft_delete("todos", rid)

    def delete_note(self, rid):
        self.soft_delete("notes", rid)

    def delete_event(self, rid):
        self.soft_delete("events", rid)

    def delete_habit(self, rid):
        self.soft_delete("habits", rid)

    def snapshot(self, table, where, params):
        self.undo_manager.snapshot(
            table,
            where,
            params,
        )
