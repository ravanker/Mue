"""Repository for reminders."""

import sqlite3


class RemindersRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def get_missed(self, limit=50):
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
