"""Mue voice assistant, text command parsing, execution and dialogs."""

from __future__ import annotations

import io
import logging
import re
import threading
import wave
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

import flet as ft

from .views.event_editor import open_event_dialog
from .views.ui import field as ui_field
from .views.ui import label, primary


@dataclass
class Intent:
    action: str
    title: str = ""
    day: str | None = None
    clock: str | None = None
    minutes: int = 25
    category: str = "Personal"
    missing: list = field(default_factory=list)


def parse(text, today=None):
    today = today or date.today()
    t = re.sub(r"^(mue|мью|мю)\b[ ,]*", "", text.strip(), flags=re.IGNORECASE)
    low = t.lower()
    if any(w in low for w in ("фокус", "focus")):
        m = re.search(r"\d+", low)
        minutes = int(m[0]) if m else 25
        return Intent("focus", minutes=max(1, min(180, minutes)))
    for word, tab in [
        ("календар", 1),
        ("calendar", 1),
        ("привычк", 2),
        ("habits", 2),
        ("заметк", 3),
        ("notes", 3),
        ("главн", 0),
    ]:
        if low.startswith(("открой", "open")) and word in low:
            return Intent("navigate", minutes=tab)
    day = None
    for word, offset in [
        ("послезавтра", 2),
        ("завтра", 1),
        ("сегодня", 0),
        ("tomorrow", 1),
        ("today", 0),
    ]:
        if word in low:
            day = (today + timedelta(days=offset)).isoformat()
            t = re.sub(word, "", t, flags=re.IGNORECASE)
            break
    m = re.search(r"\b(\d{1,2})[./](\d{1,2})(?:[./](\d{4}))?\b", t)
    if m:
        try:
            day = date(int(m[3] or today.year), int(m[2]), int(m[1])).isoformat()
        except ValueError:
            day = None
        t = t.replace(m[0], "")
    m = re.search(r"\b(?:в|at)\s+(\d{1,2})(?::(\d{2}))?\b", t, flags=re.IGNORECASE)
    clock = None
    if m:
        try:
            clock = datetime.strptime(f"{int(m[1]):02}:{int(m[2] or 0):02}", "%H:%M").strftime(
                "%H:%M"
            )
        except ValueError:
            pass
        t = t.replace(m[0], "")
    if any(w in low for w in ("что у меня", "расписание", "what is", "schedule")):
        return Intent("query", day=day or today.isoformat())
    action = "unknown"
    if low.startswith(("перенеси", "move")):
        action = "move"
    elif low.startswith(("отметь", "mark", "заверши", "complete")):
        action = "complete"
    elif re.search(r"(добавь|создай|add|create).*?(задач|task)", low):
        action = "task"
    elif low.startswith(("запиши", "добавь событ", "создай событ", "add event", "create event")):
        action = "event"
    title = re.sub(
        r"^(?:добавь|создай|запиши|перенеси|отметь|заверши|add|create|move|mark|complete)\s*(?:задачу|событие|привычку|task|event|habit)?\s*",
        "",
        t,
        flags=re.IGNORECASE,
    )
    title = re.sub(r"\b(?:на|to)\s*$", "", title).strip(" ,.")
    category = (
        "Health"
        if any(w in low for w in ("трениров", "спорт", "йога", "врач", "workout"))
        else "Personal"
    )
    missing = []
    if action in ("event", "move"):
        if not day:
            missing.append("дата")
        if not clock:
            missing.append("время")
    if action in ("event", "move", "task", "complete") and not title:
        missing.append("название")
    return Intent(action, title, day, clock, category=category, missing=missing)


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
                "Уточните: " + ", ".join(intent.missing) + ". Повторите команду целиком."
            )

        if intent.action == "navigate":
            return CommandResult(
                message="Открываю раздел.",
                tab=intent.minutes,
            )

        if intent.action == "query":
            events = self.db.get_events_for_date(intent.day)

            return CommandResult(
                "; ".join(e["time"] + " " + e["title"] for e in events)
                or "На этот день событий нет."
            )

        if intent.action == "focus":
            return CommandResult(
                message="Проверьте действие перед подтверждением.",
                confirmation=(f"Начать фокус на {intent.minutes} минут?"),
                action=lambda: self.start_focus(intent.minutes),
            )

        if intent.action == "task":
            return CommandResult(
                message="Проверьте действие перед подтверждением.",
                confirmation=(
                    f"Создать задачу «{intent.title}»"
                    + (" · " + intent.day if intent.day else "")
                    + "?"
                ),
                action=lambda: self.db.add_todo(
                    intent.title,
                    due_date=intent.day,
                ),
            )

        if intent.action == "event":
            return CommandResult(
                message=("Проверьте событие и нажмите «Сохранить»."),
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
                    intent.title.casefold() in r["title"].casefold()
                    and self.db.is_event_active(r["id"])
                )
            ]

            if len(matches) != 1:
                return CommandResult(f"Уточните полное название: найдено событий {len(matches)}.")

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
            ("task", r) for r in self.db.get_todos() if title.casefold() in r["text"].casefold()
        ]

        matches += [
            ("habit", r) for r in self.db.get_habits() if title.casefold() in r["title"].casefold()
        ]

        if len(matches) != 1:
            return CommandResult(f"Уточните полное название: найдено совпадений {len(matches)}.")

        kind, row = matches[0]

        if kind == "task":

            def action():
                return self.db.toggle_todo(row["id"], True)

            name = row["text"]

        else:
            ds = day or self.db.today().isoformat()

            def action():
                target = self.db.habit_config(row["id"], ds)["target"]

                self.db.set_habit_value(row["id"], ds, target)

            name = row["title"]

        return CommandResult(
            message="Проверьте действие перед подтверждением.",
            confirmation=f"Отметить выполненным «{name}»?",
            action=action,
        )


try:
    import numpy as np  # noqa: F401
    import sounddevice as sd

    HAS_MIC = True
except ImportError:
    sd = None  # type: ignore[assignment]
    HAS_MIC = False

try:
    import speech_recognition as sr

    HAS_SR = True
except ImportError:
    sr = None  # type: ignore[assignment]
    HAS_SR = False

try:
    import pyttsx3

    HAS_TTS = True
except ImportError:
    pyttsx3 = None  # type: ignore[assignment]
    HAS_TTS = False


SAMPLE_RATE = 16000
LISTEN_SECONDS = 5

logger = logging.getLogger(__name__)


class Mue:
    WAKE = ("mue", "мью", "мю")

    def __init__(self, app: Any):
        self.app = app
        self.listening = False
        self.recognizer: Any = sr.Recognizer() if (HAS_SR and sr is not None) else None
        self._engine: Any = None
        if HAS_TTS and pyttsx3 is not None:
            try:
                self._engine = pyttsx3.init()
                self._engine.setProperty("rate", 175)
            except Exception:
                logger.exception("Could not initialize TTS engine")
                self._engine = None

    def speak(self, text: str) -> None:
        if self._engine is not None:

            def _run() -> None:
                try:
                    self._engine.say(text)
                    self._engine.runAndWait()
                except Exception:
                    pass

            threading.Thread(target=_run, daemon=True).start()
        self.app._show_voice_feedback(text)

    def listen_once(
        self,
        on_result: Callable[[str], None],
        on_error: Callable[[str], None],
    ) -> None:
        if self.listening:
            return
        if not HAS_MIC or sd is None:
            on_error("Установи: pip install sounddevice numpy")
            return
        if not HAS_SR or sr is None or self.recognizer is None:
            on_error("Установи: pip install SpeechRecognition")
            return

        # Capture non-optional locals for the worker thread (Pylance narrowing)
        _sd = sd
        _sr = sr
        recognizer = self.recognizer
        self.listening = True

        def _worker() -> None:
            try:
                rec = _sd.rec(
                    int(LISTEN_SECONDS * SAMPLE_RATE),
                    samplerate=SAMPLE_RATE,
                    channels=1,
                    dtype="int16",
                )
                _sd.wait()
                buf = io.BytesIO()
                with wave.open(buf, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(SAMPLE_RATE)
                    wf.writeframes(rec.tobytes())
                buf.seek(0)
                with _sr.AudioFile(buf) as source:
                    audio = recognizer.record(source)
                text = recognizer.recognize_google(
                    audio, language="en-US" if self.app.lang == "en" else "ru-RU"
                )
                on_result(text)
            except Exception as e:
                name = type(e).__name__
                if name == "UnknownValueError":
                    on_error("Не разобрала речь.")
                elif name == "RequestError":
                    on_error("Нет интернета для распознавания.")
                else:
                    on_error(f"Ошибка: {e}")
            finally:
                self.listening = False

        threading.Thread(target=_worker, daemon=True).start()

    def process(self, text):

        result = self.app.commands.process(text)

        return present_command(self.app, result)


def present_command(app, result: CommandResult) -> str:
    if result.tab is not None:
        app._switch(result.tab)
    if result.open_event:
        if result.event_draft is not None:
            app.state.voice.event_draft = result.event_draft
            app.state.voice.event_time = result.event_draft.get("time")
        open_event_dialog(app, result.event_row, result.event_day)
    if result.confirmation is not None and result.action is not None:
        confirm_command(app, result)
    return result.message


def confirm_command(app, result: CommandResult):
    action = result.action
    if action is None:
        return
    used = False

    def confirm(e):
        nonlocal used
        if used:
            return
        used = True
        try:
            action()
        except ValueError as ex:
            used = False
            app.toast(str(ex))
            return
        app._close_dialog(dialog)
        app._render_body()
        app.toast("Готово")

    dialog = ft.AlertDialog(
        title=label(app, "Mue · подтверждение", 22, bold=True),
        content=label(app, result.confirmation or ""),
        actions=[
            ft.TextButton("Отмена", on_click=lambda e: app._close_dialog(dialog)),
            primary(app, "Подтвердить", confirm),
        ],
    )
    app.open_dialog(dialog)


def open_voice_dialog(app):
    command = ui_field(
        app,
        "Команда для Mue",
        "",
        autofocus=True,
        multiline=True,
        min_lines=2,
        max_lines=4,
    )

    feedback = label(
        app,
        "Например: добавь событие тренировка завтра в 18:30",
        12,
        True,
    )

    def submit(e):
        text = (command.value or "").strip()

        if not text:
            command.error_text = "Введите или произнесите команду"
            app.page.update()
            return

        app._close_dialog(dialog)

        app._show_voice_feedback(app.mue.process(text))

    def listen(e):
        feedback.value = "Слушаю…"
        app.page.update()

        def result(text):
            async def apply():
                command.value = text
                feedback.value = "Проверьте распознанный текст"
                app.page.update()

            app.page.run_task(apply)

        def error(text):
            async def apply():
                feedback.value = text
                app.page.update()

            app.page.run_task(apply)

        app.mue.listen_once(result, error)

    dialog = ft.AlertDialog(
        title=label(
            app,
            "Mue · помощник",
            22,
            bold=True,
        ),
        content=ft.Container(
            width=440,
            content=ft.Column(
                [command, feedback],
                tight=True,
            ),
        ),
        actions=[
            ft.TextButton(
                "Закрыть",
                on_click=lambda e: app._close_dialog(dialog),
            ),
            ft.TextButton(
                "Говорить",
                icon=ft.Icons.MIC,
                on_click=listen,
            ),
            primary(
                app,
                "Разобрать команду",
                submit,
            ),
        ],
    )

    app.open_dialog(dialog)
