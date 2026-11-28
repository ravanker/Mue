from __future__ import annotations

import asyncio
import logging
from concurrent.futures import Future

import flet as ft

from .constants import (
    I18N,
    MONTHS_EN,
    MONTHS_RU,
    WEEKDAY_SHORT_EN,
    WEEKDAY_SHORT_RU,
    WEEKDAYS_EN,
    WEEKDAYS_RU,
)
from .core.background import BackgroundTasks
from .core.keyboard import handle_keyboard
from .core.navigation import Navigation
from .core.settings import AppSettings
from .core.state import AppState
from .database import Database
from .services.commands import CommandService
from .services.focus import FocusTimer
from .theme import colors
from .views.dialogs import DialogManager
from .views.notifications import show_reminder
from .views.shell import AppShell
from .views.ui import label
from .views.voice_dialog import open_voice_dialog
from .voice import Mue

logger = logging.getLogger(__name__)

class DayApp:
    def __init__(self, page: ft.Page, db=None):
        self.page = page
        self.db = db or Database()

        self.settings = AppSettings(self.db)

        self.state = AppState.create(
            today=self.db.today(),
            calendar_mode=(
                self.db.get_setting("calendar_mode", "month")
                or "month"
            ),
        )

        self.dark = self._resolve_dark()

        self.dialog_manager = DialogManager(self)
        self._dialogs = self.dialog_manager.dialogs
        self.navigation = Navigation(self)

        self.live_data = {}
        self.live_hosts = {}

        self._voice_status: ft.Text = ft.Text("")

        self.focus_timer = FocusTimer()
        self.commands = CommandService(
            self.db,
            self.start_focus,
        )

        self._timer_control: ft.Text | None = None
        self._timer_ring: ft.ProgressRing | None = None

        self.mue = Mue(self)
        self.shell = AppShell(self)
        self.background = BackgroundTasks(self)
        self._resize_task: Future | None = None
        self._setup_page()
        self.refresh()

        page.on_resized = self._on_resize

        page.on_disconnect = lambda e: setattr(
            self.state.session, "alive", False
        )

        page.on_connect = lambda e: setattr(
            self.state.session, "alive", True
        )

        page.run_task(self.background.run)

        from .live_data import refresh_live

        page.run_task(refresh_live, self)


    def w(self, ru, en):
        return en if self.lang == 'en' else ru

    def t(self, key):
        return I18N.get(self.lang, I18N['ru']).get(key, key)

    def C(self):
        return colors(self.dark)

    def fs(self, value):
        return value * self.settings.text_scale

    def neon(self):
        return self.settings.neon

    def reduced_motion(self):
        return self.settings.reduced_motion

    def is_mobile(self):
        return (self.page.width or 1280) < 700

    def is_desktop(self):
        return (self.page.width or 1280) >= 1000

    def _month_name(self, m):
        return (MONTHS_EN if self.lang == 'en' else MONTHS_RU)[m]

    def _weekday_full(self, d):
        return (WEEKDAYS_EN if self.lang == 'en' else WEEKDAYS_RU)[d.weekday()]

    def _weekday_names(self):
        return WEEKDAY_SHORT_EN if self.lang == 'en' else WEEKDAY_SHORT_RU

    def _resolve_dark(self):
        if self.theme_pref == 'system':
            return self.page.platform_brightness == ft.Brightness.DARK
        return self.theme_pref != 'light'

    def _setup_page(self):
        p = self.page
        p.title = 'Mue · личное пространство'
        p.padding = 0
        p.spacing = 0
        p.theme = ft.Theme(font_family='Roboto', color_scheme_seed='#80BCD9')
        p.dark_theme = ft.Theme(font_family='Roboto', color_scheme_seed='#A969FF')
        p.window.min_width = 390
        p.window.min_height = 640
        p.window.width = 1440
        p.window.height = 900
        p.on_keyboard_event = self._keyboard
        p.on_platform_brightness_change = lambda e: self.refresh() if self.theme_pref == 'system' else None

    def refresh(self):
        self.state.navigation.sidebar_open = False
        self.state.navigation.editing_text = False
        self.dark = self._resolve_dark()
        self.page.locale_configuration = ft.LocaleConfiguration(supported_locales=[ft.Locale('ru', 'RU'), ft.Locale('en', 'US')], current_locale=ft.Locale('en', 'US') if self.lang == 'en' else ft.Locale('ru', 'RU'))
        self.page.theme_mode = ft.ThemeMode.DARK if self.dark else ft.ThemeMode.LIGHT
        self.page.bgcolor = self.C()['bg']
        self._content_host = ft.Container(expand=True)
        self._shell = self._build_shell()
        self.page.clean()
        self.page.add(self._shell)
        self._render_body()

    def _render_body(self):
        self._timer_control = None
        self._timer_ring = None
        self._timeline = None
        try:
            self._content_host.content = self._tab_content()
        except Exception as ex:
            logger.exception('Could not build screen')
            self._content_host.content = ft.Column([label(self, self.t('error_title'), 22), label(self, str(ex), 14)])
        self.page.update()

    def _tab_content(self):
        return self.navigation.content()

    def _switch(self, idx):
        self.navigation.switch(idx) 

    def toggle_dashboard_edit(self, e=None):
        self.state.dashboard.editing = not self.state.dashboard.editing
        self.state.navigation.tab = 0
        self.refresh()

    def set_theme_pref(self, pref):
        self.settings.set("theme", pref)
        self.refresh()

    def _toggle_theme(self, e=None):
        self.set_theme_pref("light" if self.dark else "dark")

    def _toggle_lang(self, e=None):
        lang = "en" if self.lang == "ru" else "ru"
        self.settings.set("lang", lang)
        self.refresh()

    def _build_shell(self):
        return self.shell.build()

    def _toolbar(self):
        return self.shell.toolbar()

    def _sidebar(self):
        return self.shell.sidebar()

    def _bottom_nav(self):
        return self.shell.bottom_nav()

    def open_dialog(self, dialog):
        self.dialog_manager.open(dialog)

    def _close_dialog(self, dialog):
        self.dialog_manager.close(dialog)

    def toast(self, text, action=None, on_action=None):
        self.dialog_manager.toast(text, action, on_action)

    def confirm_delete(self, title, action):
        self.dialog_manager.confirm_delete(title, action)

    def _show_voice_feedback(self, text):
        self.state.voice.feedback = str(text)
        self._voice_status.value = self.state.voice.feedback
        self.page.update()
        if self.is_mobile():
            self.toast(self.state.voice.feedback)

    def _on_mic_click(self, e=None):
        open_voice_dialog(self)

    def undo(self):
        if self.db.undo_delete():
            self._render_body()
            self.toast('Действие отменено')
        else:
            self.toast('Нет действий для отмены')

    def _keyboard(self, e):
        handle_keyboard(self, e)

    def reminder_notice(self, record, text):
        show_reminder(self, record, text)

    def focus_seconds(self):
        return self.focus_timer.seconds()

    def focus_toggle(self, e=None):
        self.focus_timer.toggle()
        self._render_body()

    def focus_reset(self, minutes=None):
        self.focus_timer.reset(minutes)
        self._render_body()

    def start_focus(self, minutes: int):
        self.focus_timer.reset(minutes)
        self.focus_timer.start()
        self._render_body()

    @property
    def theme_pref(self) -> str:
        return self.settings.theme

    @property
    def lang(self) -> str:
        return self.settings.lang

    def _on_resize(self, e):
        if self._resize_task is not None:
            self._resize_task.cancel()

        async def delayed_refresh():
            await asyncio.sleep(0.15)

            if self.state.session.alive:
                self.refresh()

        self._resize_task = self.page.run_task(
            delayed_refresh
        )

def main(page):
    DayApp(page)

def run():
    ft.app(target=main)
