from __future__ import annotations

import asyncio
import logging
from concurrent.futures import Future

import flet as ft

from .config import (
    I18N,
    MONTHS_EN,
    MONTHS_RU,
    WEEKDAY_SHORT_EN,
    WEEKDAY_SHORT_RU,
    WEEKDAYS_EN,
    WEEKDAYS_RU,
    accent_gradient,
    card_gradient,
    colors,
    glow_shadow,
    soft_bg_gradient,
)
from .database import Database
from .focus import FocusTimer
from .reminders import BackgroundTasks, show_reminder
from .state import AppSettings, AppState
from .tray import TrayController
from .views import build_calendar, build_habits, build_notes, build_today
from .views.settings import build_settings
from .views.ui import DialogManager, icon_button, label, primary
from .voice import CommandService, Mue, open_voice_dialog

logger = logging.getLogger(__name__)


class DayApp:
    SCREENS = (build_today, build_calendar, build_habits, build_notes, build_settings)

    def __init__(self, page: ft.Page, db=None):
        self.page = page
        self.db = db or Database()

        self.settings = AppSettings(self.db)

        self.state = AppState.create(
            today=self.db.today(),
            calendar_mode=(self.db.get_setting("calendar_mode", "month") or "month"),
        )

        self.dark = self._resolve_dark()

        self.dialog_manager = DialogManager(self)
        self._dialogs = self.dialog_manager.dialogs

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
        self.background = BackgroundTasks(self)
        self._resize_task: Future | None = None
        self._setup_page()
        self.tray = TrayController(self)
        if self.tray.start():
            page.window.prevent_close = True
            page.window.on_event = self.tray.on_window_event
        self.refresh()

        page.on_resized = self._on_resize

        page.on_disconnect = lambda e: setattr(self.state.session, "alive", False)

        page.on_connect = lambda e: setattr(self.state.session, "alive", True)

        page.run_task(self.background.run)

        from .live_data import refresh_live

        page.run_task(refresh_live, self)

    def w(self, ru, en):
        return en if self.lang == "en" else ru

    def t(self, key):
        return I18N.get(self.lang, I18N["ru"]).get(key, key)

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
        p.theme = ft.Theme(font_family="Roboto", color_scheme_seed="#F57824")
        p.dark_theme = ft.Theme(font_family="Roboto", color_scheme_seed="#F57824")
        p.window.min_width = 390
        p.window.min_height = 640
        p.window.width = 1440
        p.window.height = 900
        p.on_keyboard_event = self._keyboard
        p.on_platform_brightness_change = lambda e: (
            self.refresh() if self.theme_pref == "system" else None
        )

    def refresh(self):
        self.state.navigation.sidebar_open = False
        self.state.navigation.editing_text = False
        self.dark = self._resolve_dark()
        self.page.locale_configuration = ft.LocaleConfiguration(
            supported_locales=[ft.Locale("ru", "RU"), ft.Locale("en", "US")],
            current_locale=ft.Locale("en", "US") if self.lang == "en" else ft.Locale("ru", "RU"),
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
        return type(self).SCREENS[self.state.navigation.tab](self)

    def _switch(self, idx):
        if not 0 <= idx < len(self.SCREENS):
            raise ValueError(f"Unknown screen: {idx}")
        if self.state.navigation.tab != idx:
            self.state.navigation.tab = idx
            self.refresh()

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
        app = self
        mobile = app.is_mobile()
        content = ft.Column(
            [
                self._toolbar(),
                ft.Container(
                    content=app._content_host,
                    expand=True,
                    padding=ft.padding.only(
                        left=16 if mobile else (242 if app.is_desktop() else 106),
                        right=16 if mobile else 28,
                        bottom=16,
                        top=8,
                    ),
                ),
                *([self._bottom_nav()] if mobile else []),
            ],
            expand=True,
            spacing=0,
        )
        children = [ft.Container(content=content, left=0, right=0, top=0, bottom=0)]
        if not mobile:
            rail = self._sidebar()
            rail.left = 20
            rail.top = 124
            children.append(rail)
        return ft.Container(
            expand=True,
            gradient=soft_bg_gradient(app.dark) if app.neon() > 0 else None,
            bgcolor=app.C()["bg"],
            content=ft.Stack(children, expand=True, clip_behavior=ft.ClipBehavior.NONE),
        )

    def _toolbar(self):
        app = self
        C = app.C()
        app._voice_status = ft.Text(
            app.state.voice.feedback,
            size=12,
            color=C["text_sec"],
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        group = ft.Container(
            padding=4,
            border_radius=18,
            gradient=card_gradient(app.dark),
            border=ft.border.all(1, C["border"]),
            content=ft.Row(
                [
                    icon_button(
                        app,
                        ft.Icons.CHECK if app.state.dashboard.editing else ft.Icons.EDIT_OUTLINED,
                        "Завершить редактирование"
                        if app.state.dashboard.editing
                        else "Редактировать главный экран",
                        app.toggle_dashboard_edit,
                        app.state.dashboard.editing,
                    ),
                    icon_button(
                        app,
                        ft.Icons.PERSON_OUTLINE,
                        app.w("Личный кабинет", "Profile"),
                        lambda e: app._switch(4),
                        app.state.navigation.tab == 4,
                    ),
                    icon_button(
                        app,
                        ft.Icons.MIC_NONE,
                        app.w("Mue · голосовой помощник", "Mue · voice assistant"),
                        app._on_mic_click,
                    ),
                    icon_button(
                        app,
                        ft.Icons.LIGHT_MODE_OUTLINED if app.dark else ft.Icons.DARK_MODE_OUTLINED,
                        app.w("Переключить тему", "Switch theme"),
                        app._toggle_theme,
                    ),
                ],
                spacing=2,
                tight=True,
            ),
        )
        return ft.Container(
            height=76,
            padding=ft.padding.symmetric(horizontal=20 if app.is_mobile() else 28),
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.AUTO_AWESOME, color=C["accent_2"], size=26),
                    label(app, "Mue", 24, bold=True),
                    ft.Container(expand=True),
                    *(
                        []
                        if app.is_mobile()
                        else [ft.Container(content=app._voice_status, width=280)]
                    ),
                    *(
                        [primary(app, app.w("Добавить", "Add"), lambda e: app._create_item())]
                        if app.is_desktop()
                        else []
                    ),
                    group,
                ],
                spacing=10,
            ),
        )

    def _sidebar(self):
        app = self
        C = app.C()
        labels = []
        items = [
            (ft.Icons.SPACE_DASHBOARD_OUTLINED, app.t("today"), 0),
            (ft.Icons.CALENDAR_MONTH_OUTLINED, app.t("calendar"), 1),
            (ft.Icons.CHECKLIST_ROUNDED, app.t("habits"), 2),
            (ft.Icons.STICKY_NOTE_2_OUTLINED, app.t("notes"), 3),
            (ft.Icons.SETTINGS_OUTLINED, app.w("Настройки", "Settings"), 4),
        ]
        rows = []
        for icon, title, idx in items:
            active = app.state.navigation.tab == idx
            caption = label(
                app,
                title,
                14,
                bold=active,
                visible=app.is_desktop() or app.state.navigation.sidebar_open,
                expand=True,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            )
            labels.append(caption)
            rows.append(
                ft.Container(
                    height=48,
                    border_radius=14,
                    gradient=accent_gradient(app.dark) if active else None,
                    content=ft.TextButton(
                        content=ft.Row(
                            [
                                ft.Icon(
                                    icon, size=22, color="#FFFFFF" if active else C["text_sec"]
                                ),
                                caption,
                            ],
                            spacing=14,
                        ),
                        tooltip=title,
                        on_click=lambda e, i=idx: app._switch(i),
                        style=ft.ButtonStyle(
                            padding=12, shape=ft.RoundedRectangleBorder(radius=14)
                        ),
                    ),
                )
            )
        rail = ft.Container(
            width=198 if app.is_desktop() or app.state.navigation.sidebar_open else 72,
            height=310,
            padding=10,
            border_radius=24,
            gradient=card_gradient(app.dark),
            border=ft.border.all(1, C["border"]),
            shadow=glow_shadow("#F57824", 28, 0.22 * app.neon()),
            animate=None if app.reduced_motion() else ft.Animation(180, ft.AnimationCurve.EASE_OUT),
            content=ft.Column(rows, spacing=10, tight=True),
        )

        def hover(e):
            app.state.navigation.sidebar_open = e.data == "true"
            rail.width = 198 if app.is_desktop() or app.state.navigation.sidebar_open else 72
            for x in labels:
                x.visible = app.state.navigation.sidebar_open
            rail.update()

        if not app.is_desktop():
            rail.on_hover = hover

        def focus(e):
            app.state.navigation.sidebar_open = True
            rail.width = 198
            for x in labels:
                x.visible = True
            rail.update()

        for row in rows:
            if isinstance(row.content, ft.TextButton):
                row.content.on_focus = focus
        return rail

    def _bottom_nav(self):
        app = self
        return ft.Container(
            height=60,
            padding=6,
            bgcolor=app.C()["nav"],
            content=ft.Row(
                [
                    icon_button(
                        app,
                        icon,
                        app.t(key),
                        lambda e, i=i: app._switch(i),
                        i == app.state.navigation.tab,
                    )
                    for i, (icon, key) in enumerate(
                        [
                            (ft.Icons.SPACE_DASHBOARD_OUTLINED, "today"),
                            (ft.Icons.CALENDAR_MONTH_OUTLINED, "calendar"),
                            (ft.Icons.CHECKLIST, "habits"),
                            (ft.Icons.STICKY_NOTE_2_OUTLINED, "notes"),
                        ]
                    )
                ],
                alignment=ft.MainAxisAlignment.SPACE_AROUND,
            ),
        )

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
            self.toast("Действие отменено")
        else:
            self.toast("Нет действий для отмены")

    def _keyboard(self, e):
        app = self
        key = e.key.lower()
        if key == "escape" and app._dialogs:
            app._close_dialog(app._dialogs[-1])
            return
        if app._dialogs or app.state.navigation.editing_text:
            return
        if e.ctrl and key in ("1", "2", "3", "4"):
            app._switch(int(key) - 1)
        elif e.ctrl and key == "n":
            app._create_item()
        elif e.ctrl and key == "z":
            app.undo()

    def _create_item(self):
        app = self
        if app.state.navigation.tab == 1:
            from .views.event_editor import open_event_dialog

            open_event_dialog(app, None, app.state.calendar.selected_day)
        elif app.state.navigation.tab == 2:
            from .views.habits import _habit_dialog

            _habit_dialog(app)
        elif app.state.navigation.tab == 3:
            app.state.notes.current_id = app.db.add_note(
                app.t("new_note") or app.w("Новая заметка", "New note"), ""
            )
            app._render_body()
        else:
            from .views.task_editor import edit_task

            edit_task(app)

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

        self._resize_task = self.page.run_task(delayed_refresh)


def main(page):
    DayApp(page)


def run():
    ft.app(target=main)
