
"""Repository for application settings."""

import sqlite3


class SettingsRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def get(self, key, default=None):
        row = self.conn.execute(
            "SELECT value FROM settings WHERE key = ?",
            (key,),
        ).fetchone()

        return row["value"] if row else default

    def set(self, key, value):
        self.conn.execute(
            "INSERT OR REPLACE INTO settings "
            "(key, value) VALUES (?, ?)",
            (key, value),
        )

        self.conn.commit()
