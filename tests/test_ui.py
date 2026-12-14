"""Headless Flet smoke checks for the simplified application."""

import logging
from types import SimpleNamespace

import flet as ft
import pytest

from day_planner.app import DayApp
from day_planner.database import Database


class TestPage:
    __test__ = False

    def __init__(self, width):
        self.width = width
        self.height = 900
        self.window = SimpleNamespace()
        self.platform_brightness = ft.Brightness.DARK
        self.controls = []
        self.dialogs = []

    def clean(self):
        self.controls.clear()

    def add(self, *controls):
        self.controls.extend(controls)

    def update(self):
        pass

    def run_task(self, *args):
        # No network requests or infinite background loop in a headless test.
        return None

    def open(self, control):
        self.dialogs.append(control)

    def close(self, control):
        self.dialogs.remove(control)


@pytest.fixture
def app_factory(monkeypatch):
    databases = []
    # Tests do not start an audio engine, even on a developer's computer.
    monkeypatch.setattr("day_planner.voice.HAS_TTS", False)

    def create(width):
        db = Database(":memory:")
        databases.append(db)
        return DayApp(TestPage(width), db)

    yield create
    for db in databases:
        db.close()


def assert_serializable(control):
    assert len(control._build_add_commands(index={}, added_controls=[])) > 1


@pytest.mark.parametrize("width", [390, 850, 1440])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_all_screens_and_calendar_modes(app_factory, width, theme, caplog):
    app = app_factory(width)
    app.set_theme_pref(theme)
    for tab in range(5):
        app._switch(tab)
        assert app.state.navigation.tab == tab
        assert_serializable(app._shell)

    app._switch(1)
    for mode in ("month", "week", "day"):
        app.state.calendar.mode = mode
        app._render_body()
        assert_serializable(app._shell)

    # _render_body reports build errors by showing an error screen.
    assert not any(record.levelno >= logging.ERROR for record in caplog.records)


def test_voice_and_task_dialogs(app_factory):
    app = app_factory(1440)
    app._on_mic_click()
    assert_serializable(app._dialogs[-1])
    app._close_dialog(app._dialogs[-1])

    app._create_item()
    assert_serializable(app._dialogs[-1])
    app._close_dialog(app._dialogs[-1])
    assert not app._dialogs
