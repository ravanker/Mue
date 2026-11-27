import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from .constants import LEGEND
from .storage import StorageFeatures

DB_PATH = Path(__file__).resolve().parent.parent / "day_planner.db"


class Database(StorageFeatures):
    def __init__(self, path: str | Path = DB_PATH):
        self.path = path
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.backup_before_migration()
        self._create_tables()
        self._migrate()
        self.upgrade_schema()
        self._seed_if_empty()
        self.ensure_task_occurrences()

    # ── schema ──────────────────────────────────
    def _create_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                title TEXT NOT NULL,
                tag TEXT NOT NULL,
                recurrence TEXT DEFAULT NULL,
                recurrence_end TEXT DEFAULT NULL
            );

            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT DEFAULT '',
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            );

            CREATE TABLE IF NOT EXISTS habits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                color TEXT NOT NULL DEFAULT '#60A5FA',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                archived INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS habit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                habit_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                UNIQUE(habit_id, date),
                FOREIGN KEY (habit_id) REFERENCES habits(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_events_date ON events(date);
            CREATE INDEX IF NOT EXISTS idx_notes_updated ON notes(updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_habit_logs_date ON habit_logs(date);
            CREATE INDEX IF NOT EXISTS idx_habit_logs_habit ON habit_logs(habit_id);
        """)
        self.conn.commit()

    def _migrate(self):
        cols = {r[1] for r in self.conn.execute("PRAGMA table_info(events)").fetchall()}
        if "recurrence" not in cols:
            self.conn.execute(
                "ALTER TABLE events ADD COLUMN recurrence TEXT DEFAULT NULL"
            )
        if "recurrence_end" not in cols:
            self.conn.execute(
                "ALTER TABLE events ADD COLUMN recurrence_end TEXT DEFAULT NULL"
            )
        for name, definition in (
            ("duration", "INTEGER NOT NULL DEFAULT 60"),
            ("location", "TEXT NOT NULL DEFAULT ''"),
            ("description", "TEXT NOT NULL DEFAULT ''"),
        ):
            if name not in cols:
                self.conn.execute(f"ALTER TABLE events ADD COLUMN {name} {definition}")
        self.conn.commit()

    def _seed_if_empty(self):
        if self.get_setting("demo_seeded"):
            return
        if any(
            self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("todos", "events", "notes", "habits")
        ):
            self.set_setting("demo_seeded", "existing")
            return
        today = self.today()
        tasks = [
            "Подготовить отчёт по проекту",
            "Повторить китайские тоны",
            "Проверить макет приложения",
            "Записаться на тренировку",
            "Купить продукты",
            "Позвонить родным",
            "Прочитать 20 страниц",
            "Закончить практическую работу",
            "Разобрать почту",
            "Составить план недели",
            "Сохранить резервную копию",
            "Прогуляться",
        ]
        with self.conn:
            self.conn.executemany(
                "INSERT INTO todos(text,done) VALUES (?,?)",
                [(t, int(i in (0, 4, 8, 9))) for i, t in enumerate(tasks)],
            )
            titles = [
                ("09:00", "Планирование дня", "Personal"),
                ("10:30", "Работа над приложением", "Work"),
                ("14:00", "Практика Kotlin", "Study"),
                ("18:30", "Тренировка", "Health"),
            ]
            for offset in range(-14, 29):
                d = today + timedelta(days=offset)
                for i, (time, title, tag) in enumerate(titles):
                    if offset == 0 or (offset + i) % 3 == 0:
                        self.conn.execute(
                            "INSERT INTO events(date,time,title,tag) VALUES (?,?,?,?)",
                            (d.isoformat(), time, title, tag),
                        )
            for offset, time, title, tag in [
                (2, "16:00", "Сдать практическую работу", "Deadline"),
                (5, "12:00", "Поездка за город", "Travel"),
                (7, "15:00", "Показать дизайн проекта", "Deadline"),
            ]:
                self.conn.execute(
                    "INSERT INTO events(date,time,title,tag) VALUES (?,?,?,?)",
                    ((today + timedelta(days=offset)).isoformat(), time, title, tag),
                )
            notes = [
                (
                    "План на неделю",
                    "• Закончить интерфейс приложения\n• Китайский каждый день по 25 минут\n• Три тренировки\n• Время для отдыха",
                ),
                (
                    "Идеи для приложения",
                    "Единые карточки, быстрый поиск, удобная навигация и две согласованные темы.",
                ),
                (
                    "Китайский · повторение",
                    "Пиньинь, четыре тона, приветствия. Повторить слова и записать произношение.",
                ),
                ("Список покупок", "Овощи\nФрукты\nКофе\nХлеб"),
                (
                    "Конспект Kotlin",
                    "onCreate — создание Activity. setContentView — установка разметки экрана.",
                ),
                ("Выходные", "Прогулка у моря, кино и встреча с друзьями."),
                (
                    "Цели месяца",
                    "Завершить проект, поддерживать привычки, уделять время обучению.",
                ),
                (
                    "Встреча по проекту",
                    "Обсудить главную страницу, проверить формы и состояния ошибок.",
                ),
            ]
            self.conn.executemany(
                "INSERT INTO notes(title,content) VALUES (?,?)", notes
            )
            from .constants import HABIT_COLORS

            for i, title in enumerate(
                [
                    "Китайский · 25 минут",
                    "Чтение · 20 минут",
                    "Прогулка",
                    "Зарядка",
                    "Вода в течение дня",
                    "Сон до полуночи",
                ]
            ):
                cur = self.conn.execute(
                    "INSERT INTO habits(title,color) VALUES (?,?)",
                    (title, HABIT_COLORS[i]),
                )
                for offset in range(28):
                    if (offset + i) % 5 not in (2, 4):
                        self.conn.execute(
                            "INSERT INTO habit_logs(habit_id,date) VALUES (?,?)",
                            (
                                cur.lastrowid,
                                (today - timedelta(days=offset)).isoformat(),
                            ),
                        )
            self.conn.execute(
                "INSERT INTO settings(key,value) VALUES ('demo_seeded','v2')"
            )

    # ── settings ────────────────────────────────
    def get_setting(self, key, default=None):
        row = self.conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
        return row["value"] if row else default

    def set_setting(self, key, value):
        self.conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            (key, value),
        )
        self.conn.commit()

    # ── todos ───────────────────────────────────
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

    # ── events helpers ──────────────────────────
    @staticmethod
    def _occurs_on(event, target: date) -> bool:
        """Check if event occurs on target date (date object, not string)."""
        try:
            start = datetime.strptime(event["date"], "%Y-%m-%d").date()
        except (ValueError, TypeError):
            return False

        if not event["recurrence"]:
            return start == target

        if target < start:
            return False

        end_raw = event["recurrence_end"]
        if end_raw:
            try:
                if target > datetime.strptime(end_raw, "%Y-%m-%d").date():
                    return False
            except ValueError:
                pass

        delta = (target - start).days
        rec = event["recurrence"]
        if rec == "daily":
            return True
        if rec == "weekly":
            return delta % 7 == 0
        if rec == "monthly":
            return start.day == target.day
        return False

    @staticmethod
    def _matches_filters(row, tag_filter, query: str) -> bool:
        if tag_filter is not None and row["tag"] not in tag_filter:
            return False
        if query:
            q = query.lower()
            if (
                q not in (row["title"] or "").lower()
                and q not in (row["tag"] or "").lower()
            ):
                return False
        return True

    def _all_events(self):
        return self.conn.execute(
            "SELECT id, date, time, title, tag, recurrence, recurrence_end, duration, location, description FROM events"
        ).fetchall()

    def get_events_for_month(self, year, month, tag_filter=None):
        """Return set of YYYY-MM-DD strings that have ≥1 matching event."""
        return set(self.get_event_tags_for_month(year, month, tag_filter).keys())

    def add_event(
        self,
        date,
        time,
        title,
        tag,
        recurrence=None,
        recurrence_end=None,
        duration=60,
        location="",
        description="",
    ):
        cur = self.conn.execute(
            "INSERT INTO events(date,time,title,tag,recurrence,recurrence_end,duration,location,description) VALUES (?,?,?,?,?,?,?,?,?)",
            (
                date,
                time,
                title,
                tag,
                recurrence or None,
                recurrence_end or None,
                duration,
                location,
                description,
            ),
        )
        self.conn.commit()
        return cur.lastrowid

    def update_event(
        self,
        event_id,
        date,
        time,
        title,
        tag,
        recurrence=None,
        recurrence_end=None,
        duration=60,
        location="",
        description="",
    ):
        self.snapshot("events", "id=?", (event_id,))
        self.conn.execute(
            "UPDATE events SET date=?,time=?,title=?,tag=?,recurrence=?,recurrence_end=?,duration=?,location=?,description=? WHERE id=?",
            (
                date,
                time,
                title,
                tag,
                recurrence or None,
                recurrence_end or None,
                duration,
                location,
                description,
                event_id,
            ),
        )
        self.conn.commit()

    def event_stats_for_range(self, start_str, end_str):
        counts = {t: 0 for t in LEGEND}
        for ev in self.get_events_in_range(start_str, end_str):
            tag = ev["tag"]
            if tag in counts:
                counts[tag] += 1
        return counts

    # ── notes ───────────────────────────────────
    def get_notes(self, query=""):
        if query:
            q = f"%{query}%"
            return self.conn.execute(
                """SELECT id, title, content, updated_at FROM notes
                   WHERE deleted_at IS NULL AND (title LIKE ? OR content LIKE ?)
                   ORDER BY updated_at DESC""",
                (q, q),
            ).fetchall()
        return self.conn.execute(
            "SELECT id, title, content, updated_at FROM notes WHERE deleted_at IS NULL ORDER BY updated_at DESC"
        ).fetchall()

    def get_note(self, note_id):
        return self.conn.execute(
            "SELECT id, title, content, updated_at FROM notes WHERE deleted_at IS NULL AND id = ?",
            (note_id,),
        ).fetchone()

    def add_note(self, title="New note", content=""):
        now = datetime.now().isoformat()
        cur = self.conn.execute(
            "INSERT INTO notes (title, content, updated_at) VALUES (?, ?, ?)",
            (title, content, now),
        )
        self.conn.commit()
        return cur.lastrowid

    def update_note(self, note_id, title, content):
        now = datetime.now().isoformat()
        self.conn.execute(
            "UPDATE notes SET title = ?, content = ?, updated_at = ? WHERE id = ?",
            (title, content, now, note_id),
        )
        self.conn.commit()

    # ── habits ──────────────────────────────────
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

    def close(self):
        self.conn.close()
