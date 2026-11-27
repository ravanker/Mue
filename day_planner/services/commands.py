
"""Application command processing."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..voice_intents import parse


@dataclass
class CommandResult:
    message: str

    confirmation: str | None = None
    action: Callable[[], Any] | None = None

    tab: int | None = None

    open_event: bool = False
    event_day: str | None = None
    event_row: dict | None = None
    event_draft: dict | None = None


class CommandService:
    def __init__(
        self,
        db,
        start_focus: Callable[[int], None],
    ):
        self.db = db
        self.start_focus = start_focus

    def process(self, text: str) -> CommandResult:
        intent = parse(text, self.db.today())

        if intent.missing:
            return CommandResult(
                "Уточните: "
                + ", ".join(intent.missing)
                + ". Повторите команду целиком."
            )

        if intent.action == "navigate":
            return CommandResult(
                message="Открываю раздел.",
                tab=intent.minutes,
            )

        if intent.action == "query":
            events = self.db.get_events_for_date(
                intent.day
            )

            return CommandResult(
                "; ".join(
                    e["time"] + " " + e["title"]
                    for e in events
                )
                or "На этот день событий нет."
            )

        if intent.action == "focus":
            return CommandResult(
                message="Проверьте действие перед подтверждением.",
                confirmation=(
                    f"Начать фокус на {intent.minutes} минут?"
                ),
                action=lambda: self.start_focus(
                    intent.minutes
                ),
            )

        if intent.action == "task":
            return CommandResult(
                message="Проверьте действие перед подтверждением.",
                confirmation=(
                    f"Создать задачу «{intent.title}»"
                    + (
                        " · " + intent.day
                        if intent.day
                        else ""
                    )
                    + "?"
                ),
                action=lambda: self.db.add_todo(
                    intent.title,
                    due_date=intent.day,
                ),
            )

        if intent.action == "event":
            return CommandResult(
                message=(
                    "Проверьте событие и нажмите «Сохранить»."
                ),
                open_event=True,
                event_day=intent.day,
                event_draft={
                    "title": intent.title,
                    "tag": intent.category,
                    "time": intent.clock,
                },
            )

        if intent.action == "move":
            matches = [
                dict(r)
                for r in self.db._all_events()
                if (
                    intent.title.casefold()
                    in r["title"].casefold()
                    and self.db.is_event_active(r["id"])
                )
            ]

            if len(matches) != 1:
                return CommandResult(
                    "Уточните полное название: "
                    f"найдено событий {len(matches)}."
                )

            row = matches[0]

            if row["recurrence"]:
                return CommandResult(
                    "Для повторяющегося события выберите "
                    "нужный день в календаре и перенесите "
                    "конкретный повтор."
                )

            row["occ_date"] = intent.day
            row["time"] = intent.clock

            return CommandResult(
                message="Проверьте новую дату и время.",
                open_event=True,
                event_day=intent.day,
                event_row=row,
            )

        if intent.action == "complete":
            return self._complete(
                intent.title,
                intent.day,
            )

        return CommandResult(
            "Пример: «Добавь событие тренировка завтра "
            "в 18:30» или «Добавь задачу купить продукты»."
        )

    def _complete(
        self,
        title: str,
        day: str | None,
    ) -> CommandResult:

        matches = [
            ("task", r)
            for r in self.db.get_todos()
            if title.casefold() in r["text"].casefold()
        ]

        matches += [
            ("habit", r)
            for r in self.db.get_habits()
            if title.casefold() in r["title"].casefold()
        ]

        if len(matches) != 1:
            return CommandResult(
                "Уточните полное название: "
                f"найдено совпадений {len(matches)}."
            )

        kind, row = matches[0]

        if kind == "task":
            action = lambda: self.db.toggle_todo(
                row["id"], True
            )
            name = row["text"]

        else:
            ds = day or self.db.today().isoformat()

            def action():
                target = self.db.habit_config(
                    row["id"], ds
                )["target"]

                self.db.set_habit_value(
                    row["id"], ds, target
                )

            name = row["title"]

        return CommandResult(
            message="Проверьте действие перед подтверждением.",
            confirmation=f"Отметить выполненным «{name}»?",
            action=action,
        )
