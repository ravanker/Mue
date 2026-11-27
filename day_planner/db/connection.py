"""SQLite connection configuration."""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "day_planner.db"


def connect(
    path: str | Path = DB_PATH,
) -> sqlite3.Connection:

    conn = sqlite3.connect(
        path,
        check_same_thread=False,
    )

    try:
        conn.row_factory = sqlite3.Row

        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")

        return conn

    except Exception:
        conn.close()
        raise
