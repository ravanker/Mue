
"""Shared database features."""

import sqlite3
from abc import ABC, abstractmethod
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .db.undo import UndoManager
from .services.recurrence import next_date as next_date


class StorageFeatures(ABC):
    conn: sqlite3.Connection
    path: str | Path

    undo_manager: UndoManager

    @property
    def undo_stack(self):
        return self.undo_manager.stack

    @abstractmethod
    def get_setting(self, key: str, default=None):
        raise NotImplementedError

    @staticmethod
    @abstractmethod
    def _occurs_on(event, target: date) -> bool:
        raise NotImplementedError

    @staticmethod
    @abstractmethod
    def _matches_filters(
        row, tag_filter, query: str
    ) -> bool:
        raise NotImplementedError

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
