"""Versioned SQLite features. All dates are ISO; reminders are UTC."""

import calendar
import json
import math
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from abc import ABC, abstractmethod

def next_date(value, repeat):
    d = date.fromisoformat(value)
    if repeat == "daily":
        return (d + timedelta(days=1)).isoformat()
    if repeat == "weekly":
        return (d + timedelta(days=7)).isoformat()
    y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1])).isoformat()


class StorageFeatures(ABC):
    conn: sqlite3.Connection
    path: str | Path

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

    def backup_before_migration(self):
        if str(self.path) == ":memory:":
            return
        version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        if (
            version < 4
            and self.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table'"
            ).fetchone()
        ):
            target = Path(str(self.path) + ".pre-v4.bak")
            if not target.exists():
                with sqlite3.connect(target) as backup:
                    self.conn.backup(backup)

    def upgrade_schema(self):
        additions = {
            "todos": {
                "due_date": "TEXT",
                "due_at": "TEXT",
                "priority": "INTEGER NOT NULL DEFAULT 0",
                "category": "TEXT DEFAULT 'Personal'",
                "parent_id": "INTEGER REFERENCES todos(id)",
                "repeat": "TEXT DEFAULT ''",
                "source_id": "INTEGER",
                "template_id": "INTEGER",
                "occurrence_date": "TEXT",
                "completed_at": "TEXT",
                "deleted_at": "TEXT",
            },
            "events": {"deleted_at": "TEXT", "reminder_minutes": "INTEGER"},
            "notes": {"deleted_at": "TEXT"},
            "habits": {
                "schedule_kind": "TEXT DEFAULT 'daily'",
                "weekdays": "TEXT DEFAULT '[0,1,2,3,4,5,6]'",
                "quota": "INTEGER DEFAULT 3",
                "target": "REAL DEFAULT 1",
                "unit": "TEXT DEFAULT ''",
                "paused_until": "TEXT",
                "reminder_time": "TEXT",
                "deleted_at": "TEXT",
            },
            "habit_logs": {
                "value": "REAL NOT NULL DEFAULT 1",
                "target_snapshot": "REAL NOT NULL DEFAULT 1",
            },
        }
        with self.conn:
            for table, fields in additions.items():
                existing = {
                    r[1] for r in self.conn.execute(f"PRAGMA table_info({table})")
                }
                for key, typ in fields.items():
                    if key not in existing:
                        self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {key} {typ}")
            schema = """
                CREATE UNIQUE INDEX IF NOT EXISTS task_instance ON todos(source_id,due_date);
                CREATE TABLE IF NOT EXISTS event_exceptions(series_id INTEGER REFERENCES events(id) ON DELETE CASCADE, original_date TEXT, payload TEXT, cancelled INTEGER DEFAULT 0, PRIMARY KEY(series_id,original_date));
                CREATE TABLE IF NOT EXISTS habit_versions(habit_id INTEGER REFERENCES habits(id) ON DELETE CASCADE, effective_date TEXT, payload TEXT, PRIMARY KEY(habit_id,effective_date));
                CREATE TABLE IF NOT EXISTS reminders(id INTEGER PRIMARY KEY, entity TEXT, entity_id INTEGER, occurrence TEXT, due_utc TEXT, title TEXT, state TEXT DEFAULT 'pending', claimed_at TEXT, UNIQUE(entity,entity_id,occurrence));
                CREATE INDEX IF NOT EXISTS reminders_due ON reminders(state,due_utc);
                CREATE TABLE IF NOT EXISTS task_templates(id INTEGER PRIMARY KEY, title TEXT, start_date TEXT, repeat TEXT, priority INTEGER, category TEXT, local_time TEXT, active INTEGER DEFAULT 1);
                CREATE UNIQUE INDEX IF NOT EXISTS task_template_day ON todos(template_id,occurrence_date);
                CREATE TABLE IF NOT EXISTS notification_log(id INTEGER PRIMARY KEY, reminder_id INTEGER, at_utc TEXT, result TEXT, message TEXT);
                PRAGMA user_version=4;
            """
            for statement in schema.split(";"):
                if statement.strip():
                    self.conn.execute(statement)
        self.undo_stack = []

    def add_todo(self, text, **fields):
        text = text.strip()
        if not text:
            raise ValueError("Введите задачу")
        with self.conn:
            tid = self.conn.execute(
                "INSERT INTO todos(text) VALUES (?)", (text,)
            ).lastrowid
            self.update_todo(tid, text, **fields)
        return tid

    def update_todo(self, tid, text, **fields):
        allowed = {"due_date", "due_at", "priority", "category", "parent_id", "repeat"}
        fields = {k: v for k, v in fields.items() if k in allowed}
        if not text.strip():
            raise ValueError("Введите задачу")
        if fields.get("repeat", "") not in (
            "",
            "daily",
            "weekly",
            "monthly",
            "weekdays",
        ):
            raise ValueError("Неверное повторение")
        if fields.get("due_date"):
            date.fromisoformat(fields["due_date"])
        if fields.get("parent_id") == tid:
            raise ValueError("Задача не может быть собственной подзадачей")
        parent = fields.get("parent_id")
        seen = {tid}
        while parent:
            if parent in seen:
                raise ValueError("Цикл подзадач")
            seen.add(parent)
            r = self.conn.execute(
                "SELECT parent_id FROM todos WHERE id=?", (parent,)
            ).fetchone()
            parent = r[0] if r else None
        fields["text"] = text.strip()
        with self.conn:
            self.conn.execute(
                "UPDATE todos SET "
                + ",".join(k + "=?" for k in fields)
                + " WHERE id=?",
                (*fields.values(), tid),
            )
        if "repeat" in fields:
            self.save_task_template(tid)

    def toggle_todo(self, tid, done):
        r = self.conn.execute("SELECT * FROM todos WHERE id=?", (tid,)).fetchone()
        if not r:
            return
        now = datetime.now(timezone.utc).isoformat()
        with self.conn:
            ids = [tid]
            if done:
                for parent in ids:
                    ids.extend(
                        x[0]
                        for x in self.conn.execute(
                            "SELECT id FROM todos WHERE parent_id=? AND deleted_at IS NULL",
                            (parent,),
                        )
                        if x[0] not in ids
                    )
            for i in ids:
                self.conn.execute(
                    "UPDATE todos SET done=?,completed_at=? WHERE id=?",
                    (int(done), now if done else None, i),
                )
            if not done:
                parent = r["parent_id"]
                while parent:
                    self.conn.execute(
                        "UPDATE todos SET done=0,completed_at=NULL WHERE id=?",
                        (parent,),
                    )
                    p = self.conn.execute(
                        "SELECT parent_id FROM todos WHERE id=?", (parent,)
                    ).fetchone()
                    parent = p[0] if p else None

    def save_task_template(self, tid):
        from zoneinfo import ZoneInfo

        r = dict(self.conn.execute("SELECT * FROM todos WHERE id=?", (tid,)).fetchone())
        template = r["template_id"]
        if not r["repeat"]:
            if template:
                with self.conn:
                    self.conn.execute(
                        "UPDATE task_templates SET active=0 WHERE id=?", (template,)
                    )
            return
        if not r["due_date"]:
            return
        clock = (
            datetime.fromisoformat(r["due_at"])
            .astimezone(ZoneInfo(self.get_setting("timezone", "Asia/Vladivostok")))
            .strftime("%H:%M")
            if r["due_at"]
            else None
        )
        values = (
            r["text"],
            r["due_date"],
            r["repeat"],
            r["priority"],
            r["category"],
            clock,
        )
        with self.conn:
            if template:
                self.conn.execute(
                    "UPDATE task_templates SET title=?,start_date=?,repeat=?,priority=?,category=?,local_time=?,active=1 WHERE id=?",
                    (*values, template),
                )
            else:
                template = self.conn.execute(
                    "INSERT INTO task_templates(title,start_date,repeat,priority,category,local_time) VALUES (?,?,?,?,?,?)",
                    values,
                ).lastrowid
                self.conn.execute(
                    "UPDATE todos SET template_id=?,occurrence_date=? WHERE id=?",
                    (template, r["due_date"], tid),
                )
        self.ensure_task_occurrences()

    def ensure_task_occurrences(self, start=None, end=None):
        from zoneinfo import ZoneInfo

        start = start or self.today()
        end = end or start + timedelta(days=14)
        zone = ZoneInfo(self.get_setting("timezone", "Asia/Vladivostok"))
        with self.conn:
            for template in self.conn.execute(
                "SELECT * FROM task_templates WHERE active=1"
            ).fetchall():
                original = date.fromisoformat(template["start_date"])
                d = max(start, original)
                while d <= end:
                    repeat = template["repeat"]
                    delta = (d - original).days
                    occurs = (
                        repeat == "daily"
                        or (repeat == "weekdays" and d.weekday() < 5)
                        or (repeat == "weekly" and delta % 7 == 0)
                        or (repeat == "monthly" and d.day == original.day)
                    )
                    if occurs:
                        ds = d.isoformat()
                        at = (
                            datetime.fromisoformat(ds + "T" + template["local_time"])
                            .replace(tzinfo=zone)
                            .astimezone(timezone.utc)
                            .isoformat()
                            if template["local_time"]
                            else None
                        )
                        self.conn.execute(
                            "INSERT OR IGNORE INTO todos(text,due_date,due_at,priority,category,repeat,template_id,occurrence_date) VALUES (?,?,?,?,?,?,?,?)",
                            (
                                template["title"],
                                ds,
                                at,
                                template["priority"],
                                template["category"],
                                repeat,
                                template["id"],
                                ds,
                            ),
                        )
                    d += timedelta(days=1)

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
        if entry[0] == "snapshot":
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
                self.conn.execute(f"DELETE FROM {table} WHERE " + where, params)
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
        table, rows = entry
        with self.conn:
            for rid, deleted, archived in rows:
                self.conn.execute(
                    f"UPDATE {table} SET deleted_at=? WHERE id=?", (deleted, rid)
                )
                if table == "habits":
                    self.conn.execute(
                        "UPDATE habits SET archived=? WHERE id=?", (archived, rid)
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

    def get_events_for_date(self, ds, tag_filter=None, query=""):
        target = date.fromisoformat(ds)
        result = []
        for row in self.conn.execute("SELECT * FROM events WHERE deleted_at IS NULL"):
            base = dict(row)
            exceptions = self.conn.execute(
                "SELECT * FROM event_exceptions WHERE series_id=?", (row["id"],)
            ).fetchall()
            excluded = {r["original_date"] for r in exceptions}
            if self._occurs_on(base, target) and ds not in excluded:
                result.append({**base, "occ_date": ds, "original_date": ds})
            for ex in exceptions:
                if ex["cancelled"]:
                    continue
                merged = {**base, **json.loads(ex["payload"] or "{}")}
                if merged["date"] == ds:
                    result.append(
                        {**merged, "occ_date": ds, "original_date": ex["original_date"]}
                    )
        return sorted(
            [r for r in result if self._matches_filters(r, tag_filter, query)],
            key=lambda r: r["time"],
        )

    def get_events_in_range(self, start_str, end_str, tag_filter=None):
        d = date.fromisoformat(start_str)
        end = date.fromisoformat(end_str)
        rows = []
        while d <= end:
            rows.extend(self.get_events_for_date(d.isoformat(), tag_filter))
            d += timedelta(days=1)
        return rows

    def get_event_tags_for_month(self, year, month, tag_filter=None):
        result = {}
        for day in range(1, calendar.monthrange(year, month)[1] + 1):
            ds = date(year, month, day).isoformat()
            tags = list(
                dict.fromkeys(
                    r["tag"] for r in self.get_events_for_date(ds, tag_filter)
                )
            )
            if tags:
                result[ds] = tags
        return result

    def set_exception(self, sid, original, payload=None, cancelled=False):
        self.snapshot(
            "event_exceptions", "series_id=? AND original_date=?", (sid, original)
        )
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO event_exceptions VALUES (?,?,?,?)",
                (sid, original, json.dumps(payload or {}), int(cancelled)),
            )

    def conflicts(self, ds, clock, duration, exclude=None):
        start = datetime.fromisoformat(ds + "T" + clock)
        end = start + timedelta(minutes=duration)
        rows = self.get_events_in_range(
            (start.date() - timedelta(days=1)).isoformat(), end.date().isoformat()
        )
        return [
            r
            for r in rows
            if (r["id"], r["original_date"]) != exclude
            and datetime.fromisoformat(r["occ_date"] + "T" + r["time"]) < end
            and datetime.fromisoformat(r["occ_date"] + "T" + r["time"])
            + timedelta(minutes=r["duration"])
            > start
        ]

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

    def snapshot(self, table, where, params):
        assert table in ("event_exceptions", "events")
        rows = [
            dict(r)
            for r in self.conn.execute(f"SELECT * FROM {table} WHERE " + where, params)
        ]
        self.undo_stack.append(("snapshot", table, rows, where, params))

    def habit_week_count(self, hid, day=None):
        d = day or self.today()
        start = d - timedelta(days=d.weekday())
        return sum(
            self.is_habit_done(hid, (start + timedelta(days=i)).isoformat())
            for i in range(7)
        )
