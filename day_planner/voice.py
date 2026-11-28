"""Голосовой помощник Mue (без PyAudio)."""

from __future__ import annotations

import io
import logging
import threading
import wave
from collections.abc import Callable
from typing import Any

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
        from .views.command_dialog import present_command

        result = self.app.commands.process(text)

        return present_command(self.app, result)