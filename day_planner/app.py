from __future__ import annotations

import asyncio
import logging
from datetime import date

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
from .core.keyboard import handle_keyboard
from .database import Database
from .services.focus import FocusTimer
from .theme import colors
from .views import build_calendar, build_habits, build_notes, build_today
from .views.dialogs import DialogManager
from .views.settings import build_settings
from .views.shell import AppShell
from .views.ui import label
from .voice import Mue

logger = logging.getLogger(__name__)


class DayApp:
    def __init__(self, page: ft.Page, db=None):
        self.page = page
        self.db = db or Database()
        self.theme_pref = self.db.get_setting("theme", "dark")
        self.dark = self._resolve_dark()
        self.lang: str = self.db.get_setting("lang", "ru") or "ru"
        self.calendar_mode = self.db.get_setting("calendar_mode", "month")
        self.editing_text = False
        self.dialog_manager = DialogManager(self)
        self._dialogs = self.dialog_manager.dialogs
        self._reminder_tick = 0
        self.tab = 0
        self.active_tags = set()
        self.dashboard_edit = False
        self.live_data = {}
        self.live_hosts = {}
        self.note_scroll = 0
        self.event_query = ""
        self.note_search = ""
        self.cal_month = self.habits_month = self.db.today().replace(day=1)
        self.selected_day = self.db.today().isoformat()
        self.current_note_id = None
        self.widget_pages = {}
        self.dashboard_page = 0
        self.todo_filter = "open"
        self.note_drafts = {}
        self.profile_draft = None
        self.sidebar_open = False
        self._voice_text = ""
        self._voice_status: ft.Text = ft.Text("")
        self.focus_timer = FocusTimer()

        self._timer_control: ft.Text | None = None
        self._timer_ring: ft.ProgressRing | None = None
        self._alive = True
        self.mue = Mue(self)
        self.shell = AppShell(self)

        self._setup_page()
        self.refresh()
        page.on_resized = lambda e: self.refresh()
        page.on_disconnect = lambda e: setattr(self, "_alive", False)
        page.on_connect = lambda e: setattr(self, "_alive", True)
        page.run_task(self._clock)
        from .live_data import refresh_live

        page.run_task(refresh_live, self)

    def w(self, ru, en):
        return en if self.lang == "en" else ru

    def t(self, key):
        return I18N.get(self.lang, I18N["ru"]).get(key, key)

    def C(self):
        return colors(self.dark)

    def fs(self, value):
        scale = self.db.get_setting("text_scale", "1")
        return value * float(scale if scale is not None else "1")

    def neon(self):
        intensity = self.db.get_setting("neon", "0.7")
        return float(intensity if intensity is not None else "0.7")

    def reduced_motion(self):
        return self.db.get_setting("reduced_motion", "0") == "1"

    def is_mobile(self):
        return (self.page.width or 1280) < 700

    def is_desktop(self):
        return (self.page.width or 1280) >= 1000

    def _month_name(self, m):
        return (MONTHS_EN if self.lang == "en" else MONTHS_RU)[m]

    def _weekday_full(self, d):
        return (WEEKDAYS_EN if self.lang == "en" else WEEKDAYS_RU)[d.weekday()]

    def _weekday_names(self):
        return WEEKDAY_SHORT_EN if self.lang == "en" else WEEKDAY_SHORT_RU

    def _resolve_dark(self):
        if self.theme_pref == "system":
            return self.page.platform_brightness == ft.Brightness.DARK
        return self.theme_pref != "light"

    def _setup_page(self):
        p = self.page
        p.title = "Mue · личное пространство"
        p.padding = 0
        p.spacing = 0
        p.theme = ft.Theme(font_family="Roboto", color_scheme_seed="#80BCD9")
        p.dark_theme = ft.Theme(font_family="Roboto", color_scheme_seed="#A969FF")
        p.window.min_width = 390
        p.window.min_height = 640
        p.window.width = 1440
        p.window.height = 900
        p.on_keyboard_event = self._keyboard
        p.on_platform_brightness_change = lambda e: (
            self.refresh() if self.theme_pref == "system" else None
        )

    def refresh(self):
        self.sidebar_open = False
        self.editing_text = False
        self.dark = self._resolve_dark()
        self.page.locale_configuration = ft.LocaleConfiguration(
            supported_locales=[ft.Locale("ru", "RU"), ft.Locale("en", "US")],
            current_locale=ft.Locale("en", "US")
            if self.lang == "en"
            else ft.Locale("ru", "RU"),
        )
        self.page.theme_mode = ft.ThemeMode.DARK if self.dark else ft.ThemeMode.LIGHT
        self.page.bgcolor = self.C()["bg"]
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
            logger.exception("Could not build screen")
            self._content_host.content = ft.Column(
                [label(self, self.t("error_title"), 22), label(self, str(ex), 14)]
            )
        self.page.update()

    def _tab_content(self):
        return [build_today, build_calendar, build_habits, build_notes, build_settings][
            self.tab
        ](self)

    def _switch(self, idx):
        self.tab = idx
        self.refresh()

    def set_theme_pref(self, pref):
        self.theme_pref = pref
        self.db.set_setting("theme", pref)
        self.refresh()

    def toggle_dashboard_edit(self, e=None):
        self.dashboard_edit = not self.dashboard_edit
        self.tab = 0
        self.refresh()

    def _toggle_theme(self, e=None):
        self.set_theme_pref("light" if self.dark else "dark")

    def _toggle_lang(self, e=None):
        self.lang = "en" if self.lang == "ru" else "ru"
        self.db.set_setting("lang", self.lang)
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
        self._voice_text = str(text)
        self._voice_status.value = self._voice_text
        self.page.update()
        if self.is_mobile():
            self.toast(self._voice_text)

    def _on_mic_click(self, e=None):
        from .views.ui import field, primary

        command = field(
            self,
            "Команда для Mue",
            "",
            autofocus=True,
            multiline=True,
            min_lines=2,
            max_lines=4,
        )
        feedback = label(
            self, "Например: добавь событие тренировка завтра в 18:30", 12, True
        )

        def submit(e):
            text = (command.value or "").strip()
            if not text:
                command.error_text = "Введите или произнесите команду"
                self.page.update()
                return
            self._close_dialog(dialog)
            self._show_voice_feedback(self.mue.process(text))

        def listen(e):
            feedback.value = "Слушаю…"
            self.page.update()

            def result(text):
                async def apply():
                    command.value = text
                    feedback.value = "Проверьте распознанный текст"
                    self.page.update()

                self.page.run_task(apply)

            def error(text):
                async def apply():
                    feedback.value = text
                    self.page.update()

                self.page.run_task(apply)

            self.mue.listen_once(result, error)

        dialog = ft.AlertDialog(
            title=label(self, "Mue · помощник", 22, bold=True),
            content=ft.Container(
                width=440, content=ft.Column([command, feedback], tight=True)
            ),
            actions=[
                ft.TextButton("Закрыть", on_click=lambda e: self._close_dialog(dialog)),
                ft.TextButton("Говорить", icon=ft.Icons.MIC, on_click=listen),
                primary(self, "Разобрать команду", submit),
            ],
        )
        self.open_dialog(dialog)

    def undo(self):
        if self.db.undo_delete():
            self._render_body()
            self.toast("Действие отменено")
        else:
            self.toast("Нет действий для отмены")

    def _keyboard(self, e):
        handle_keyboard(self, e)

    def reminder_notice(self, record, text):
        def open_item(e):
            if record["entity"] == "event":
                ds = record["occurrence"]
                ex = self.db.conn.execute(
                    "SELECT payload FROM event_exceptions WHERE series_id=? AND original_date=?",
                    (record["entity_id"], ds),
                ).fetchone()
                if ex:
                    import json

                    ds = json.loads(ex[0]).get("date", ds)
                self.selected_day = ds
                self.cal_month = date.fromisoformat(ds).replace(day=1)
                self._switch(1)
            elif record["entity"] == "habit":
                self._switch(2)
            else:
                from .views.task_editor import edit_task

                row = next(
                    (r for r in self.db.get_todos() if r["id"] == record["entity_id"]),
                    None,
                )
                if row:
                    edit_task(self, row=row)

        self.page.open(
            ft.SnackBar(content=ft.Text(text), action="Открыть", on_action=open_item)
        )

    def focus_seconds(self):
        return self.focus_timer.seconds()

    def focus_toggle(self, e=None):
        self.focus_timer.toggle()
        self._render_body()

    def focus_reset(self, minutes=None):
        self.focus_timer.reset(minutes)
        self._render_body()

    async def _clock(self):
        while True:
            await asyncio.sleep(1)
            if not self._alive:
                continue
            self._reminder_tick += 1
            if self._reminder_tick >= 20:
                self._reminder_tick = 0
                try:
                    from .reminders import dispatch, sync

                    reminder_db = (
                        Database(self.db.path)
                        if str(self.db.path) != ":memory:"
                        else self.db
                    )
                    try:
                        sync(reminder_db)
                        dispatch(
                            reminder_db,
                            self.toast,
                            on_notification=self.reminder_notice,
                        )
                    finally:
                        if reminder_db is not self.db:
                            reminder_db.conn.close()
                except Exception:
                    logger.exception("Reminder dispatch failed")
            if self.focus_timer.tick():
                self.toast(
                    self.w(
                        "Фокус-сессия завершена. Сделайте перерыв.",
                        "Focus session complete. Take a break.",
                    )
                )
                self._render_body()
                continue

            if self.focus_timer.running:
                sec = self.focus_timer.seconds()

                if self._timer_control is not None:
                    self._timer_control.value = f"{sec // 60:02}:{sec % 60:02}"
                    self._timer_control.update()

                if self._timer_ring is not None:
                    self._timer_ring.value = self.focus_timer.progress
                    self._timer_ring.update()


def main(page):
    DayApp(page)


def run():
    ft.app(target=main)
