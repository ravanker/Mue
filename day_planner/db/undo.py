
"""Database undo history."""

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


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
        self.stack: list[
            DeleteEntry | SnapshotEntry
        ] = []

    def soft_delete(self, table, rid):
        if table not in ("todos", "notes", "events", "habits"):
            raise ValueError(f"Unknown table: {table}")

        ids = [rid]

        if table == "todos":
            for parent in ids:
                ids.extend(
                    r[0]
                    for r in self.conn.execute(
                        "SELECT id FROM todos "
                        "WHERE parent_id=? AND deleted_at IS NULL",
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
                            row["archived"]
                            if table == "habits"
                            else None,
                        )
                    )

                self.conn.execute(
                    f"UPDATE {table} SET deleted_at=?"
                    + (
                        ",archived=1"
                        if table == "habits"
                        else ""
                    )
                    + " WHERE id=?",
                    (
                        datetime.now(timezone.utc).isoformat(),
                        i,
                    ),
                )

        self.stack.append(
            DeleteEntry(table, old)
        )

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

        self.stack.append(
            SnapshotEntry(table, rows, where, params)
        )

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
                    f"UPDATE {entry.table} "
                    "SET deleted_at=? WHERE id=?",
                    (deleted, rid),
                )

                if entry.table == "habits":
                    self.conn.execute(
                        "UPDATE habits "
                        "SET archived=? WHERE id=?",
                        (archived, rid),
                    )

    def _restore_snapshot(self, entry: SnapshotEntry):
        with self.conn:
            if entry.table == "events":
                for row in entry.rows:
                    values = {
                        k: v
                        for k, v in row.items()
                        if k != "id"
                    }

                    self.conn.execute(
                        "UPDATE events SET "
                        + ",".join(k + "=?" for k in values)
                        + " WHERE id=?",
                        (*values.values(), row["id"]),
                    )

                return

            self.conn.execute(
                f"DELETE FROM {entry.table} WHERE "
                + entry.where,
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
