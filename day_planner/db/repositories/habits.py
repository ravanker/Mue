"""Repository for habits."""

import json
import math
import sqlite3
from datetime import date, timedelta


class HabitsRepository:
    def __init__(self, conn: sqlite3.Connection, today):
        self.conn = conn
        self.today = today

    def get_habits(self, include_archived=False):
        if include_archived:
            return self.conn.execute("SELECT * FROM habits ORDER BY id").fetchall()
        return self.conn.execute(
            "SELECT * FROM habits WHERE archived = 0 ORDER BY id"
        ).fetchall()

    def add_habit(self, title, color="#60A5FA"):
        cur = self.conn.execute(
            "INSERT INTO habits (title, color) VALUES (?, ?)", (title, color)
        )
        self.conn.commit()
        return cur.lastrowid

    def update_habit(self, habit_id, title, color):
        self.conn.execute(
            "UPDATE habits SET title = ?, color = ? WHERE id = ?",
            (title, color, habit_id),
        )
        self.conn.commit()

    def get_habit_completion_rate(self, habit_id, days=30):
        """Share of last `days` days that were completed (0..1)."""
        end = date.today()
        start = end - timedelta(days=days - 1)
        rows = self.conn.execute(
            "SELECT COUNT(*) AS c FROM habit_logs "
            "WHERE habit_id = ? AND date >= ? AND date <= ?",
            (habit_id, start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")),
        ).fetchone()
        return (rows["c"] or 0) / days

    def configure_habit(self, hid, **fields):
        allowed = {
            "schedule_kind",
            "weekdays",
            "quota",
            "target",
            "unit",
            "paused_until",
            "reminder_time",
        }
        fields = {k: v for k, v in fields.items() if k in allowed}
        if "target" in fields and (
            not math.isfinite(fields["target"]) or fields["target"] <= 0
        ):
            raise ValueError("Цель должна быть положительным числом")
        with self.conn:
            self.conn.execute(
                "UPDATE habits SET "
                + ",".join(k + "=?" for k in fields)
                + " WHERE id=?",
                (*fields.values(), hid),
            )
            config = dict(
                self.conn.execute("SELECT * FROM habits WHERE id=?", (hid,)).fetchone()
            )
            self.conn.execute(
                "INSERT OR REPLACE INTO habit_versions VALUES (?,?,?)",
                (hid, self.today().isoformat(), json.dumps(config)),
            )

    def habit_config(self, hid, ds):
        row = self.conn.execute(
            "SELECT payload FROM habit_versions WHERE habit_id=? AND effective_date<=? ORDER BY effective_date DESC LIMIT 1",
            (hid, ds),
        ).fetchone()
        if row:
            return json.loads(row[0])
        h = dict(
            self.conn.execute("SELECT * FROM habits WHERE id=?", (hid,)).fetchone()
        )
        # Before first edit, original habits were daily binary marks.
        if self.conn.execute(
            "SELECT 1 FROM habit_versions WHERE habit_id=?", (hid,)
        ).fetchone():
            h.update(schedule_kind="daily", target=1, paused_until=None)
        return h

    def habit_due(self, hid, ds):
        h = self.habit_config(hid, ds)
        if h["paused_until"] and ds <= h["paused_until"]:
            return False
        return h["schedule_kind"] != "weekdays" or date.fromisoformat(
            ds
        ).weekday() in json.loads(h["weekdays"])

    def set_habit_value(self, hid, ds, value):
        if date.fromisoformat(ds) != self.today():
            raise ValueError("Можно изменять отметки только за сегодня")
        if not self.habit_due(hid, ds):
            raise ValueError("День отдыха или пауза")
        h = self.habit_config(hid, ds)
        if not math.isfinite(float(value)) or float(value) < 0:
            raise ValueError("Введите конечное неотрицательное число")
        with self.conn:
            self.conn.execute(
                "INSERT INTO habit_logs(habit_id,date,value,target_snapshot) VALUES (?,?,?,?) ON CONFLICT(habit_id,date) DO UPDATE SET value=excluded.value",
                (hid, ds, max(0, float(value)), h["target"]),
            )

    def is_habit_done(self, hid, ds):
        r = self.conn.execute(
            "SELECT value,target_snapshot FROM habit_logs WHERE habit_id=? AND date=?",
            (hid, ds),
        ).fetchone()
        return bool(r and r[0] >= r[1])

    def toggle_habit(self, hid, ds):
        done = self.is_habit_done(hid, ds)
        self.set_habit_value(
            hid, ds, 0 if done else self.habit_config(hid, ds)["target"]
        )
        return not done

    def get_habit_logs_for_range(self, start, end):
        return {
            (r[0], r[1])
            for r in self.conn.execute(
                "SELECT habit_id,date FROM habit_logs WHERE date BETWEEN ? AND ? AND value>=target_snapshot",
                (start, end),
            )
        }

    def get_habit_streak(self, hid, up_to=None):
        d = (
            date.fromisoformat(up_to)
            if isinstance(up_to, str)
            else up_to or self.today()
        )
        h = self.habit_config(hid, d.isoformat())
        streak = 0
        if h["schedule_kind"] == "quota":
            start = d - timedelta(days=d.weekday())
            for _ in range(520):
                conf = self.habit_config(hid, start.isoformat())
                count = sum(
                    self.is_habit_done(hid, (start + timedelta(days=i)).isoformat())
                    for i in range(7)
                )
                if count >= conf["quota"]:
                    streak += 1
                elif start != d - timedelta(days=d.weekday()):
                    break
                start -= timedelta(days=7)
            return streak
        if not self.is_habit_done(hid, d.isoformat()):
            d -= timedelta(days=1)
        for _ in range(3660):
            ds = d.isoformat()
            if self.habit_due(hid, ds):
                if not self.is_habit_done(hid, ds):
                    break
                streak += 1
            d -= timedelta(days=1)
        return streak

    def habit_week_count(self, hid, day=None):
        d = day or self.today()
        start = d - timedelta(days=d.weekday())
        return sum(
            self.is_habit_done(hid, (start + timedelta(days=i)).isoformat())
            for i in range(7)
        )

    def get_log(self, hid, ds):
        return self.conn.execute(
            """
            SELECT value, target_snapshot
            FROM habit_logs
            WHERE habit_id=? AND date=?
            """,
            (hid, ds),
        ).fetchone()
