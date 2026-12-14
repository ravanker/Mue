"""SQLite connection, schema migrations and initial demo data."""

import sqlite3
from datetime import timedelta
from pathlib import Path

from .config import HABIT_COLORS

DB_PATH = Path(__file__).resolve().parents[1] / "day_planner.db"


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


def create_tables(conn: sqlite3.Connection) -> None:
    conn.executescript("""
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
    conn.commit()


def migrate(conn: sqlite3.Connection) -> None:
    cols = {r[1] for r in conn.execute("PRAGMA table_info(events)").fetchall()}

    if "recurrence" not in cols:
        conn.execute("ALTER TABLE events ADD COLUMN recurrence TEXT DEFAULT NULL")

    if "recurrence_end" not in cols:
        conn.execute("ALTER TABLE events ADD COLUMN recurrence_end TEXT DEFAULT NULL")

    for name, definition in (
        ("duration", "INTEGER NOT NULL DEFAULT 60"),
        ("location", "TEXT NOT NULL DEFAULT ''"),
        ("description", "TEXT NOT NULL DEFAULT ''"),
    ):
        if name not in cols:
            conn.execute(f"ALTER TABLE events ADD COLUMN {name} {definition}")

    conn.commit()


def backup_before_migration(
    conn: sqlite3.Connection,
    path: str | Path,
) -> None:

    if str(path) == ":memory:":
        return

    version = conn.execute("PRAGMA user_version").fetchone()[0]

    if version < 4 and conn.execute("SELECT 1 FROM sqlite_master WHERE type='table'").fetchone():
        target = Path(str(path) + ".pre-v4.bak")

        if not target.exists():
            backup = sqlite3.connect(target)

            try:
                conn.backup(backup)
            finally:
                backup.close()


def upgrade_schema(conn: sqlite3.Connection) -> None:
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
    with conn:
        for table, fields in additions.items():
            existing = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
            for key, typ in fields.items():
                if key not in existing:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {key} {typ}")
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
                conn.execute(statement)


def initialize_schema(
    conn: sqlite3.Connection,
    path: str | Path,
) -> None:

    backup_before_migration(conn, path)
    create_tables(conn)
    migrate(conn)
    upgrade_schema(conn)


def seed_if_empty(db):
    if db.get_setting("demo_seeded"):
        return

    if any(
        db.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in ("todos", "events", "notes", "habits")
    ):
        db.set_setting("demo_seeded", "existing")
        return

    today = db.today()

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

    with db.conn:
        db.conn.executemany(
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
                    db.conn.execute(
                        "INSERT INTO events(date,time,title,tag) VALUES (?,?,?,?)",
                        (d.isoformat(), time, title, tag),
                    )

        for offset, time, title, tag in [
            (2, "16:00", "Сдать практическую работу", "Deadline"),
            (5, "12:00", "Поездка за город", "Travel"),
            (7, "15:00", "Показать дизайн проекта", "Deadline"),
        ]:
            db.conn.execute(
                "INSERT INTO events(date,time,title,tag) VALUES (?,?,?,?)",
                (
                    (today + timedelta(days=offset)).isoformat(),
                    time,
                    title,
                    tag,
                ),
            )

        notes = [
            (
                "План на неделю",
                "• Закончить интерфейс приложения\n"
                "• Китайский каждый день по 25 минут\n"
                "• Три тренировки\n"
                "• Время для отдыха",
            ),
            (
                "Идеи для приложения",
                "Единые карточки, быстрый поиск, удобная навигация и две согласованные темы.",
            ),
            (
                "Китайский · повторение",
                "Пиньинь, четыре тона, приветствия. Повторить слова и записать произношение.",
            ),
            (
                "Список покупок",
                "Овощи\nФрукты\nКофе\nХлеб",
            ),
            (
                "Конспект Kotlin",
                "onCreate — создание Activity. setContentView — установка разметки экрана.",
            ),
            (
                "Выходные",
                "Прогулка у моря, кино и встреча с друзьями.",
            ),
            (
                "Цели месяца",
                "Завершить проект, поддерживать привычки, уделять время обучению.",
            ),
            (
                "Встреча по проекту",
                "Обсудить главную страницу, проверить формы и состояния ошибок.",
            ),
        ]

        db.conn.executemany(
            "INSERT INTO notes(title,content) VALUES (?,?)",
            notes,
        )

        habits = [
            "Китайский · 25 минут",
            "Чтение · 20 минут",
            "Прогулка",
            "Зарядка",
            "Вода в течение дня",
            "Сон до полуночи",
        ]

        for i, title in enumerate(habits):
            cur = db.conn.execute(
                "INSERT INTO habits(title,color) VALUES (?,?)",
                (title, HABIT_COLORS[i]),
            )

            for offset in range(28):
                if (offset + i) % 5 not in (2, 4):
                    db.conn.execute(
                        "INSERT INTO habit_logs(habit_id,date) VALUES (?,?)",
                        (
                            cur.lastrowid,
                            (today - timedelta(days=offset)).isoformat(),
                        ),
                    )

        db.conn.execute("INSERT INTO settings(key,value) VALUES ('demo_seeded','v2')")
