
"""Repository for user notes."""

import sqlite3
from datetime import datetime


class NotesRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def get_all(self, query=""):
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

    def get(self, note_id):
        return self.conn.execute(
            """
            SELECT id, title, content, updated_at
            FROM notes
            WHERE deleted_at IS NULL AND id = ?
            """,
            (note_id,),
        ).fetchone()

    def add(self, title="New note", content=""):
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

    def update(self, note_id, title, content):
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
