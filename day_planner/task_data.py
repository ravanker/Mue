"""Task persistence, filtering and input preparation."""

import sqlite3
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .config import parse_date
from .recurrence import occurs_on


class TasksRepository:
    def __init__(self, conn: sqlite3.Connection, today, get_setting):
        self.conn = conn
        self.today = today
        self.get_setting = get_setting

    def get_todos(self):
        self.ensure_task_occurrences()
        return self.conn.execute(
            "SELECT * FROM todos WHERE deleted_at IS NULL ORDER BY done, COALESCE(due_date, '9999'), priority DESC, id"
        ).fetchall()

    def todo_stats(self):
        row = self.conn.execute(
            "SELECT COUNT(*) AS total, COALESCE(SUM(done), 0) AS done FROM todos WHERE deleted_at IS NULL"
        ).fetchone()
        return int(row["done"]), int(row["total"])

    def add_todo(self, text, **fields):
        text = text.strip()
        if not text:
            raise ValueError("Введите задачу")
        with self.conn:
            tid = self.conn.execute("INSERT INTO todos(text) VALUES (?)", (text,)).lastrowid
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
            r = self.conn.execute("SELECT parent_id FROM todos WHERE id=?", (parent,)).fetchone()
            parent = r[0] if r else None
        fields["text"] = text.strip()
        with self.conn:
            self.conn.execute(
                "UPDATE todos SET " + ",".join(k + "=?" for k in fields) + " WHERE id=?",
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
                    self.conn.execute("UPDATE task_templates SET active=0 WHERE id=?", (template,))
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

                    if repeat and occurs_on(original, d, repeat):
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


def filter_tasks(rows, mode, today):
    result = []

    for row in rows:
        done = bool(row["done"])
        due = row["due_date"]

        matches = (
            mode == "all"
            or (mode == "open" and not done)
            or (mode == "done" and done)
            or (mode == "undated" and not due and not done)
            or (mode == "today" and due == today and not done)
            or (mode == "overdue" and bool(due) and due < today and not done)
        )

        if matches:
            result.append(row)

    return result


def prepare_task(
    title,
    due,
    clock,
    priority,
    category,
    repeat,
    parent,
    timezone_name,
):
    task_title = (title or "").strip()

    if not task_title:
        raise ValueError("Введите название")

    ds = parse_date(due or "") if due else None

    if due and not ds:
        raise ValueError("Проверьте дату")

    if repeat and not ds:
        raise ValueError("Для повторения нужен срок")

    at = None

    if clock:
        if not ds:
            raise ValueError("Для напоминания нужна дата")

        t = datetime.strptime(clock, "%H:%M").time()

        at = (
            datetime.combine(
                datetime.fromisoformat(ds).date(),
                t,
                ZoneInfo(timezone_name),
            )
            .astimezone(timezone.utc)
            .isoformat()
        )

    fields = {
        "due_date": ds,
        "due_at": at,
        "priority": int(priority or "0"),
        "category": category,
        "repeat": repeat,
        "parent_id": int(parent) if parent else None,
    }

    return task_title, fields
