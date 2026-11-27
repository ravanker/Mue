from __future__ import annotations

import asyncio
import logging
import math
import time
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
from .database import Database
from .theme import accent_gradient, card_gradient, colors, glow_shadow, soft_bg_gradient
from .views import build_calendar, build_habits, build_notes, build_today
from .views.settings import build_settings
from .views.ui import icon_button, label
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
        self._dialogs = []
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
        self.focus_duration = 25 * 60
        self.focus_remaining = self.focus_duration
        self.focus_deadline = None
        self.focus_running = False
        self._timer_control = None
        self._timer_ring = None
        self._alive = True
        self.mue = Mue(self)
        self._setup_page()
        self.refresh()
        self._timer_control: ft.Text | None = None
        self._timer_ring: ft.ProgressRing | None = None
        self.focus_deadline: float | None = None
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
        mobile = self.is_mobile()
        content = ft.Column(
            [
                self._toolbar(),
                ft.Container(
                    content=self._content_host,
                    expand=True,
                    padding=ft.padding.only(
                        left=16 if mobile else 106,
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
            gradient=soft_bg_gradient(self.dark) if self.neon() > 0 else None,
            bgcolor=self.C()["bg"],
            content=ft.Stack(children, expand=True, clip_behavior=ft.ClipBehavior.NONE),
        )

    def _toolbar(self):
        C = self.C()
        self._voice_status = ft.Text(
            self._voice_text,
            size=12,
            color=C["text_sec"],
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        group = ft.Container(
            padding=4,
            border_radius=18,
            gradient=card_gradient(self.dark),
            border=ft.border.all(1, C["border"]),
            content=ft.Row(
                [
                    icon_button(
                        self,
                        ft.Icons.CHECK
                        if self.dashboard_edit
                        else ft.Icons.EDIT_OUTLINED,
                        "Завершить редактирование"
                        if self.dashboard_edit
                        else "Редактировать главный экран",
                        self.toggle_dashboard_edit,
                        self.dashboard_edit,
                    ),
                    icon_button(
                        self,
                        ft.Icons.PERSON_OUTLINE,
                        self.w("Личный кабинет", "Profile"),
                        lambda e: self._switch(4),
                        self.tab == 4,
                    ),
                    icon_button(
                        self,
                        ft.Icons.MIC_NONE,
                        self.w("Mue · голосовой помощник", "Mue · voice assistant"),
                        self._on_mic_click,
                    ),
                    icon_button(
                        self,
                        ft.Icons.LIGHT_MODE_OUTLINED
                        if self.dark
                        else ft.Icons.DARK_MODE_OUTLINED,
                        self.w("Переключить тему", "Switch theme"),
                        self._toggle_theme,
                    ),
                ],
                spacing=2,
                tight=True,
            ),
        )
        return ft.Container(
            height=76,
            padding=ft.padding.symmetric(horizontal=20 if self.is_mobile() else 28),
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.AUTO_AWESOME, color=C["accent_2"], size=26),
                    label(self, "Mue", 24, bold=True),
                    ft.Container(expand=True),
                    *(
                        []
                        if self.is_mobile()
                        else [ft.Container(content=self._voice_status, width=280)]
                    ),
                    group,
                ],
                spacing=10,
            ),
        )

    def _sidebar(self):
        C = self.C()
        labels = []
        items = [
            (ft.Icons.SPACE_DASHBOARD_OUTLINED, self.t("today"), 0),
            (ft.Icons.CALENDAR_MONTH_OUTLINED, self.t("calendar"), 1),
            (ft.Icons.CHECKLIST_ROUNDED, self.t("habits"), 2),
            (ft.Icons.STICKY_NOTE_2_OUTLINED, self.t("notes"), 3),
        ]
        rows = []
        for icon, title, idx in items:
            active = self.tab == idx
            caption = label(
                self,
                title,
                14,
                bold=active,
                visible=self.sidebar_open,
                expand=True,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            )
            labels.append(caption)
            rows.append(
                ft.Container(
                    height=48,
                    border_radius=14,
                    gradient=accent_gradient(self.dark) if active else None,
                    content=ft.TextButton(
                        content=ft.Row(
                            [
                                ft.Icon(
                                    icon,
                                    size=22,
                                    color="#FFFFFF" if active else C["text_sec"],
                                ),
                                caption,
                            ],
                            spacing=14,
                        ),
                        tooltip=title,
                        on_click=lambda e, i=idx: self._switch(i),
                        style=ft.ButtonStyle(
                            padding=12, shape=ft.RoundedRectangleBorder(radius=14)
                        ),
                    ),
                )
            )
        rail = ft.Container(
            width=198 if self.sidebar_open else 72,
            height=252,
            padding=10,
            border_radius=24,
            gradient=card_gradient(self.dark),
            border=ft.border.all(1, C["border"]),
            shadow=glow_shadow("#A557F5", 28, 0.22 * self.neon()),
            animate=None
            if self.reduced_motion()
            else ft.Animation(180, ft.AnimationCurve.EASE_OUT),
            content=ft.Column(rows, spacing=10, tight=True),
        )

        def hover(e):
            self.sidebar_open = e.data == "true"
            rail.width = 198 if self.sidebar_open else 72
            for x in labels:
                x.visible = self.sidebar_open
            rail.update()

        rail.on_hover = hover

        def focus(e):
            self.sidebar_open = True
            rail.width = 198
            for x in labels:
                x.visible = True
            rail.update()

        for row in rows:
            row.content.on_focus = focus
        return rail

    def _bottom_nav(self):
        return ft.Container(
            height=60,
            padding=6,
            bgcolor=self.C()["nav"],
            content=ft.Row(
                [
                    icon_button(
                        self,
                        icon,
                        self.t(key),
                        lambda e, i=i: self._switch(i),
                        i == self.tab,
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
        dialog.bgcolor = self.C()["surface"]
        dialog.modal = True
        dialog.shape = ft.RoundedRectangleBorder(radius=24)

        def style(control):
            if isinstance(control, ft.Dropdown):
                control.bgcolor = self.C()["surface_2"]
                control.border_color = self.C()["border"]
                control.border_radius = 12
                control.color = self.C()["text"]
            for child in control._get_children():
                style(child)

        style(dialog)
        self._dialogs.append(dialog)
        self.page.open(dialog)

    def _close_dialog(self, dialog):
        self.editing_text = False
        if dialog in self._dialogs:
            self._dialogs.remove(dialog)
        self.page.close(dialog)

    def toast(self, text, action=None, on_action=None):
        self.page.open(
            ft.SnackBar(
                content=label(self, text, 14),
                bgcolor=self.C()["elevated"],
                behavior=ft.SnackBarBehavior.FLOATING,
                shape=ft.RoundedRectangleBorder(radius=16),
                action=action,
                action_color=self.C()["accent_2"],
                on_action=on_action,
                margin=ft.margin.all(16),
                elevation=5,
            )
        )

    def confirm_delete(self, title, action):
        def remove(e):
            self._close_dialog(dialog)
            action()
            self._render_body()
            if self.db.undo_stack:
                self.toast("Удалено", "Отменить", lambda e: self.undo())

        dialog = ft.AlertDialog(
            modal=True,
            title=label(self, title, 20, bold=True),
            content=label(
                self,
                self.w(
                    "Удалить выбранную запись? Удаление записи можно отменить через Ctrl+Z.",
                    "Delete the selected record? Use Ctrl+Z to undo record deletion.",
                ),
            ),
            bgcolor=self.C()["surface"],
            shape=ft.RoundedRectangleBorder(radius=24),
            actions=[
                ft.TextButton(
                    self.t("cancel"), on_click=lambda e: self._close_dialog(dialog)
                ),
                ft.TextButton(
                    self.t("delete"),
                    style=ft.ButtonStyle(color=self.C()["danger"]),
                    on_click=remove,
                ),
            ],
        )
        self.open_dialog(dialog)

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
        key = e.key.lower()
        if key == "escape" and self._dialogs:
            self._close_dialog(self._dialogs[-1])
            return
        if self._dialogs or self.editing_text:
            return
        if e.ctrl and key in ("1", "2", "3", "4"):
            self._switch(int(key) - 1)
        elif e.ctrl and key == "n":
            if self.tab == 1:
                from .views.today import open_event_dialog

                open_event_dialog(self, None, self.selected_day)
            elif self.tab == 2:
                from .views.habits import _habit_dialog

                _habit_dialog(self)
            elif self.tab == 3:
                self.current_note_id = self.db.add_note(
                    self.t("new_note") or self.w("Новая заметка", "New note"),
                    "",
                )
                self._render_body()
            else:
                from .views.task_editor import edit_task

                edit_task(self)
        elif e.ctrl and key == "z":
            self.undo()

    def reminder_notice(self, record, text):
        def open_item(e):
            if record["entity"]  == "event":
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
        deadline = self.focus_deadline

        if self.focus_running and deadline is not None:
            return max(
                0,
                math.ceil(deadline - time.monotonic()),
            )

        return self.focus_remaining

    def focus_toggle(self, e=None):
        if self.focus_running:
            self.focus_remaining = self.focus_seconds()
            self.focus_running = False
        else:
            if self.focus_remaining <= 0:
                self.focus_remaining = self.focus_duration
            self.focus_deadline = time.monotonic() + self.focus_remaining
            self.focus_running = True
        self._render_body()

    def focus_reset(self, minutes=None):
        self.focus_running = False
        if minutes:
            self.focus_duration = minutes * 60
        self.focus_remaining = self.focus_duration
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
            if self.focus_running:
                sec = self.focus_seconds()
                if sec <= 0:
                    self.focus_running = False
                    self.focus_remaining = 0
                    self.toast(
                        self.w(
                            "Фокус-сессия завершена. Сделайте перерыв.",
                            "Focus session complete. Take a break.",
                        )
                    )
                    self._render_body()
                    continue
                if self._timer_control is not None:
                    self._timer_control.value = f"{sec // 60:02}:{sec % 60:02}"

                if self._timer_ring is not None:
                    self._timer_ring.value = sec / self.focus_duration


def main(page):
    DayApp(page)


def run():
    ft.app(target=main)
