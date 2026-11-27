
"""Initial demonstration data."""

from datetime import timedelta

from ..constants import HABIT_COLORS


def seed_if_empty(db):
    if db.get_setting("demo_seeded"):
        return

    if any(
        db.conn.execute(
            f"SELECT COUNT(*) FROM {table}"
        ).fetchone()[0]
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
            [
                (t, int(i in (0, 4, 8, 9)))
                for i, t in enumerate(tasks)
            ],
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
                        "INSERT INTO events(date,time,title,tag) "
                        "VALUES (?,?,?,?)",
                        (d.isoformat(), time, title, tag),
                    )

        for offset, time, title, tag in [
            (2, "16:00", "Сдать практическую работу", "Deadline"),
            (5, "12:00", "Поездка за город", "Travel"),
            (7, "15:00", "Показать дизайн проекта", "Deadline"),
        ]:
            db.conn.execute(
                "INSERT INTO events(date,time,title,tag) "
                "VALUES (?,?,?,?)",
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
                "Единые карточки, быстрый поиск, удобная "
                "навигация и две согласованные темы.",
            ),
            (
                "Китайский · повторение",
                "Пиньинь, четыре тона, приветствия. "
                "Повторить слова и записать произношение.",
            ),
            (
                "Список покупок",
                "Овощи\nФрукты\nКофе\nХлеб",
            ),
            (
                "Конспект Kotlin",
                "onCreate — создание Activity. "
                "setContentView — установка разметки экрана.",
            ),
            (
                "Выходные",
                "Прогулка у моря, кино и встреча с друзьями.",
            ),
            (
                "Цели месяца",
                "Завершить проект, поддерживать привычки, "
                "уделять время обучению.",
            ),
            (
                "Встреча по проекту",
                "Обсудить главную страницу, проверить "
                "формы и состояния ошибок.",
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
                        "INSERT INTO habit_logs(habit_id,date) "
                        "VALUES (?,?)",
                        (
                            cur.lastrowid,
                            (
                                today - timedelta(days=offset)
                            ).isoformat(),
                        ),
                    )

        db.conn.execute(
            "INSERT INTO settings(key,value) "
            "VALUES ('demo_seeded','v2')"
        )
