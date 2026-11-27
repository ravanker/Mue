"""Голосовой помощник Mue (без PyAudio)."""

from __future__ import annotations

import io
import threading
import wave
from collections.abc import Callable
from typing import Any
from .views.event_editor import open_event_dialog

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
        import flet as ft

        from .views.today import open_event_dialog
        from .views.ui import label, primary
        from .voice_intents import parse

        intent = parse(text, self.app.db.today())
        if intent.missing:
            return (
                "Уточните: "
                + ", ".join(intent.missing)
                + ". Повторите команду целиком."
            )
        if intent.action == "navigate":
            self.app._switch(intent.minutes)
            return "Открываю раздел."
        if intent.action == "query":
            events = self.app.db.get_events_for_date(intent.day)
            return (
                "; ".join(e["time"] + " " + e["title"] for e in events)
                or "На этот день событий нет."
            )
        action: Callable[[], Any] | None = None
        summary = ""
        if intent.action == "focus":

            def start_focus():
                self.app.focus_reset(intent.minutes)
                self.app.focus_toggle()

            action = start_focus

            summary = f"Начать фокус на {intent.minutes} минут?"
        elif intent.action == "task":
            action = lambda: self.app.db.add_todo(intent.title, due_date=intent.day)
            summary = (
                "Создать задачу «"
                + intent.title
                + "»"
                + (" · " + intent.day if intent.day else "")
                + "?"
            )
        elif intent.action == "event":
            # The full event editor provides review, correction, conflict checks and save.
            self.app.event_time_draft = intent.clock
            self.app.voice_event_draft = {"title": intent.title, "tag": intent.category}
            open_event_dialog(self.app, None, intent.day)
            return "Проверьте событие и нажмите «Сохранить»."
        elif intent.action == "move":
            matches = [
                dict(r)
                for r in self.app.db._all_events()
                if intent.title.casefold() in r["title"].casefold()
                and self.app.db.conn.execute(
                    "SELECT deleted_at FROM events WHERE id=?", (r["id"],)
                ).fetchone()[0]
                is None
            ]
            if len(matches) != 1:
                return (
                    "Уточните полное название: найдено событий "
                    + str(len(matches))
                    + "."
                )
            r = matches[0]
            if r["recurrence"]:
                return "Для повторяющегося события выберите нужный день в календаре и перенесите конкретный повтор."
            r["occ_date"] = intent.day
            r["time"] = intent.clock
            open_event_dialog(self.app, r, intent.day)
            return "Проверьте новую дату и время."
        elif intent.action == "complete":
            matches = [
                ("task", r)
                for r in self.app.db.get_todos()
                if intent.title.casefold() in r["text"].casefold()
            ]
            matches += [
                ("habit", r)
                for r in self.app.db.get_habits()
                if intent.title.casefold() in r["title"].casefold()
            ]
            if len(matches) != 1:
                return (
                    "Уточните полное название: найдено совпадений "
                    + str(len(matches))
                    + "."
                )
            kind, r = matches[0]
            if kind == "task":
                action = lambda: self.app.db.toggle_todo(r["id"], True)
            else:
                ds = intent.day or self.app.db.today().isoformat()
                action = lambda: self.app.db.set_habit_value(
                    r["id"], ds, self.app.db.habit_config(r["id"], ds)["target"]
                )
            summary = (
                "Отметить выполненным «"
                + (r["text"] if kind == "task" else r["title"])
                + "»?"
            )
        if action is None:
            return "Пример: «Добавь событие тренировка завтра в 18:30» или «Добавь задачу купить продукты»."
        used = {"value": False}

        def confirm(e):
            if used["value"]:
                return
            try:
                action()
            except ValueError as ex:
                self.app.toast(str(ex))
                return
            used["value"] = True
            self.app._close_dialog(dialog)
            self.app._render_body()
            self.app.toast("Готово")

        dialog = ft.AlertDialog(
            title=label(self.app, "Mue · подтверждение", 22, bold=True),
            content=label(self.app, summary),
            actions=[
                ft.TextButton(
                    "Отмена", on_click=lambda e: self.app._close_dialog(dialog)
                ),
                primary(self.app, "Подтвердить", confirm),
            ],
        )
        self.app.open_dialog(dialog)
        return "Проверьте действие перед подтверждением."
