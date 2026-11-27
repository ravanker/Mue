"""Голосовой помощник Кэтнисс (без PyAudio)."""
from __future__ import annotations

import io
import re
import threading
import wave
from datetime import date, timedelta
from typing import Any, Callable, Optional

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


class Katniss:
    WAKE = ("кэтнисс", "катнесс", "katniss", "кетнисс")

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
                text = recognizer.recognize_google(audio, language="ru-RU")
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

    def process(self, text: str) -> str:
        t = (text or "").lower().strip()
        if not t:
            return "Ничего не услышала."

        for w in self.WAKE:
            t = t.replace(w, "").strip(" ,.")
        t = re.sub(r"^[,.\s]+", "", t)

        if any(x in t for x in ("открой заметк", "заметки")):
            self.app._switch(3)
            return "Открываю заметки."
        if any(x in t for x in ("открой календар", "календарь")):
            self.app._switch(1)
            return "Открываю календарь."
        if "открой сегодня" in t or (t.strip() in ("сегодня", "открой сегодня")):
            self.app._switch(0)
            return "Открываю Сегодня."
        if any(x in t for x in ("открой привычк", "привычки")):
            self.app._switch(2)
            return "Открываю привычки."

        if any(x in t for x in ("запиши", "добавь событ", "создай событ")) or (
            "календар" in t and any(x in t for x in ("запиши", "добавь"))
        ):
            return self._add_event_from_text(t)

        if any(x in t for x in ("отметь", "отметил", "сделал", "прочитал", "прочитала")):
            return self._mark_habit_or_todo(t)

        if any(x in t for x in ("добавь задачу", "новая задача")):
            title = re.sub(r".*(задач[уае]|todo)\s*", "", t, flags=re.I).strip(" .,")
            if title:
                self.app.db.add_todo(title.capitalize())
                self.app._render_body()
                return f"Добавила задачу: {title}."
            return "Какую задачу добавить?"

        return "Не поняла команду. Попробуй иначе."

    def _add_event_from_text(self, t: str) -> str:
        today = date.today()
        if "сегодня" in t:
            d = today
        elif "послезавтра" in t:
            d = today + timedelta(days=2)
        elif "завтра" in t:
            d = today + timedelta(days=1)
        else:
            m_date = re.search(r"(\d{1,2})[./](\d{1,2})(?:[./](\d{2,4}))?", t)
            if m_date:
                day, month = int(m_date.group(1)), int(m_date.group(2))
                year = int(m_date.group(3) or today.year)
                if year < 100:
                    year += 2000
                d = date(year, month, day)
            else:
                d = today + timedelta(days=1)

        m_time = re.search(r"в\s+(\d{1,2})[:.\s]?(\d{0,2})", t)
        if m_time:
            hh = int(m_time.group(1))
            mm = int(m_time.group(2) or 0)
            time_str = f"{hh:02d}:{mm:02d}"
        else:
            time_str = "09:00"

        title = t
        for junk in (
            "запиши", "добавь", "создай", "в календарь", "календарь", "событие",
            "на сегодня", "на завтра", "на послезавтра", "сегодня", "завтра",
            "послезавтра",
        ):
            title = title.replace(junk, " ")
        title = re.sub(r"\d{1,2}[./]\d{1,2}(?:[./](\d{2,4}))?", " ", title)
        title = re.sub(r"\bв\s+\d{1,2}[:.\s]?\d{0,2}\b", " ", title)
        title = re.sub(r"\s+", " ", title).strip(" .,")
        if not title:
            title = "Событие"

        tag = "Personal"
        if any(x in t for x in ("тренировк", "спорт", "зал", "бег", "йог")):
            tag = "Deadline"
        elif any(x in t for x in ("работ", "встреч", "звонок", "клиент")):
            tag = "Work"
        elif any(x in t for x in ("учёб", "учеб", "лекци", "экзамен", "урок")):
            tag = "Study"
        elif any(x in t for x in ("врач", "здоров", "больниц")):
            tag = "Health"

        date_str = d.strftime("%Y-%m-%d")
        self.app.db.add_event(date_str, time_str, title.capitalize(), tag)
        self.app._render_body()
        return f"Записала «{title}» на {d.strftime('%d.%m')} в {time_str}."

    def _mark_habit_or_todo(self, t: str) -> str:
        habits = self.app.db.get_habits()
        today_str = date.today().strftime("%Y-%m-%d")

        for h in habits:
            name = (h["title"] or "").lower()
            if any(w in t for w in name.split() if len(w) > 3):
                self.app.db.toggle_habit(h["id"], today_str)
                self.app._render_body()
                return f"Отметила привычку «{h['title']}»."

        title = re.sub(
            r".*(отметь|отметил[аи]?|сделал[аи]?|прочитал[аи]?)\s*(что\s+)?(я\s+)?",
            "", t, flags=re.I,
        ).strip(" .,")
        if title:
            self.app.db.add_todo(title.capitalize())
            self.app._render_body()
            return f"Добавила в задачи: {title}."
        return "Не нашла подходящую привычку."
