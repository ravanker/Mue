"""Versioned SQLite features. All dates are ISO; reminders are UTC."""

import calendar
import sqlite3
from abc import ABC, abstractmethod
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal


def next_date(value, repeat):
    d = date.fromisoformat(value)
    if repeat == "daily":
        return (d + timedelta(days=1)).isoformat()
    if repeat == "weekly":
        return (d + timedelta(days=7)).isoformat()
    y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1])).isoformat()


DeleteEntry = tuple[
    str,
    list[tuple[int, str | None, int | None]],
]

SnapshotEntry = tuple[
    Literal["snapshot"],
    str,
    list[dict[str, Any]],
    str,
    Any,
]


class StorageFeatures(ABC):
    conn: sqlite3.Connection
    path: str | Path

    undo_stack: list[DeleteEntry | SnapshotEntry]

    @abstractmethod
    def get_setting(self, key: str, default=None):
        raise NotImplementedError

    @staticmethod
    @abstractmethod
    def _occurs_on(event, target: date) -> bool:
        raise NotImplementedError

    @staticmethod
    @abstractmethod
    def _matches_filters(row, tag_filter, query: str) -> bool:
        raise NotImplementedError

    def now(self):
        from zoneinfo import ZoneInfo

        return datetime.now(ZoneInfo(self.get_setting("timezone", "Asia/Vladivostok")))

    def today(self):
        return self.now().date()






    def soft_delete(self, table, rid):
        assert table in ("todos", "notes", "events", "habits")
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
                    f"SELECT * FROM {table} WHERE id=?", (i,)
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
                    (datetime.now(timezone.utc).isoformat(), i),
                )
        self.undo_stack.append((table, old))

    def undo_delete(self):
        if not self.undo_stack:
            return False

        entry = self.undo_stack.pop()

        if len(entry) == 5:
            _, table, rows, where, params = entry

            with self.conn:
                if table == "events":
                    for row in rows:
                        values = {k: v for k, v in row.items() if k != "id"}

                        self.conn.execute(
                            "UPDATE events SET "
                            + ",".join(k + "=?" for k in values)
                            + " WHERE id=?",
                            (*values.values(), row["id"]),
                        )

                    return True

                self.conn.execute(
                    f"DELETE FROM {table} WHERE " + where,
                    params,
                )

                for row in rows:
                    self.conn.execute(
                        f"INSERT INTO {table}("
                        + ",".join(row)
                        + ") VALUES ("
                        + ",".join("?" for _ in row)
                        + ")",
                        tuple(row.values()),
                    )

            return True

        table, deleted_rows = entry

        with self.conn:
            for rid, deleted, archived in deleted_rows:
                self.conn.execute(
                    f"UPDATE {table} SET deleted_at=? WHERE id=?",
                    (deleted, rid),
                )

                if table == "habits":
                    self.conn.execute(
                        "UPDATE habits SET archived=? WHERE id=?",
                        (archived, rid),
                    )

        return True

    def delete_todo(self, rid):
        self.soft_delete("todos", rid)

    def delete_note(self, rid):
        self.soft_delete("notes", rid)

    def delete_event(self, rid):
        self.soft_delete("events", rid)

    def delete_habit(self, rid):
        self.soft_delete("habits", rid)














    def snapshot(self, table, where, params):
        assert table in ("event_exceptions", "events")
        rows = [
            dict(r)
            for r in self.conn.execute(f"SELECT * FROM {table} WHERE " + where, params)
        ]
        self.undo_stack.append(("snapshot", table, rows, where, params))

