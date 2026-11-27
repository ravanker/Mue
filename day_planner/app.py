from __future__ import annotations

from datetime import date
from typing import Optional

import flet as ft

from .database import Database
from .constants import (
    I18N, LEGEND,
    MONTHS_EN, MONTHS_RU, WEEKDAYS_EN, WEEKDAYS_RU,
    WEEKDAY_SHORT_EN, WEEKDAY_SHORT_RU,
)
from .theme import colors, soft_shadow, glow_shadow, scale, is_mobile
from .voice import Katniss
from .views import build_today, build_calendar, build_habits, build_notes
from .views.settings import build_settings


class DayApp:
    selected_day: Optional[str]
    current_note_id: Optional[int]
    note_search: str
    event_query: str
    tab: int
    dark: bool
    lang: str
    theme_pref: str  # "light" | "dark" | "system"

    def __init__(self, page: ft.Page):
        self.page = page
        self.db = Database()
        self.theme_pref = self.db.get_setting("theme", "dark") or "dark"
        self.dark = self._resolve_dark()
        self.lang = self.db.get_setting("lang", "ru") or "ru"
        if self.lang not in I18N:
            self.lang = "ru"
        self.active_tags: set[str] = set(LEGEND.keys())
        self.event_query = ""
        self.tab = 0
        self.cal_month = date.today().replace(day=1)
        self.selected_day = None
        self.habits_month = date.today().replace(day=1)
        self.current_note_id = None
        self.note_search = ""
        self.katniss = Katniss(self)
        self._voice_status = ft.Text("", size=12, color="#747A72")
        self._content_host = ft.Container(expand=True)
        self._setup_page()
        setattr(page, "on_resized", self._on_resized)
        self._shell = self._build_shell()
        page.add(self._shell)
        self._render_body()

    def _resolve_dark(self) -> bool:
        if self.theme_pref == "dark":
            return True
        if self.theme_pref == "light":
            return False
        # system — fall back to light if platform theme unknown
        try:
            return self.page.platform_brightness == ft.Brightness.DARK
        except Exception:
            return False

    def t(self, key: str) -> str:
        return I18N.get(self.lang, I18N["en"]).get(key, key)

    def fs(self, base):
        return scale(self.page.width, base)

    def is_desktop(self):
        return (self.page.width or 1200) >= 1000

    def is_mobile(self):
        return is_mobile(self.page.width)

    def C(self):
        return colors(self.dark)

    def _month_name(self, m):
        return (MONTHS_RU if self.lang == "ru" else MONTHS_EN)[m]

    def _weekday_full(self, d):
        return (WEEKDAYS_RU if self.lang == "ru" else WEEKDAYS_EN)[d.weekday()]

    def _weekday_names(self):
        return WEEKDAY_SHORT_RU if self.lang == "ru" else WEEKDAY_SHORT_EN

    def _close_dialog(self, dialog):
        dialog.open = False
        self.page.update()

    def confirm_delete(self, title, action):
        def remove(e):
            self._close_dialog(dialog)
            action()
            self._render_body()
        dialog = ft.AlertDialog(modal=True,title=ft.Text(title),
            content=ft.Text("Это действие нельзя отменить. Удалить запись?"),
            bgcolor=self.C()["surface"],shape=ft.RoundedRectangleBorder(radius=22),
            actions=[ft.TextButton("Отмена",on_click=lambda e:self._close_dialog(dialog)),
                     ft.ElevatedButton("Удалить",bgcolor=self.C()["danger_soft"],color=self.C()["danger"],on_click=remove)])
        self.page.overlay.append(dialog)
        dialog.open=True
        self.page.update()

    def _show_voice_feedback(self, text: str):
        if getattr(self, "_voice_status", None) is not None:
            self._voice_status.value = str(text)
            self.page.update()

    def _setup_page(self):
        p = self.page
        p.title = "Mue"
        p.padding = 0
        p.spacing = 0
        p.bgcolor = colors(self.dark)["bg"]
        p.theme_mode = ft.ThemeMode.DARK if self.dark else ft.ThemeMode.LIGHT
        try:
            p.window.min_width = 360
            p.window.min_height = 560
            p.window.width = 1280
            p.window.height = 860
        except Exception:
            pass
        p.theme = ft.Theme(font_family="Segoe UI", color_scheme_seed="#7441E8")
        p.dark_theme = ft.Theme(font_family="Segoe UI", color_scheme_seed="#9254F4")

    def _on_resized(self, e):
        self.refresh()

    def _build_shell(self):
        C = self.C()
        self._voice_status = ft.Text("", size=12, color=C["text_sec"])
        content = ft.Column([
            self._toolbar(),
            ft.Container(content=self._content_host, expand=True,
                         padding=16 if self.is_mobile() else 28),
        ], expand=True, spacing=0)
        if self.is_mobile():
            body = ft.Column([content, self._bottom_nav()], expand=True, spacing=0)
        else:
            body = ft.Row([self._sidebar(), content], expand=True, spacing=0)
        return ft.Container(content=body, expand=True, bgcolor=C["bg"])

    def _sidebar(self):
        C = self.C()
        compact = (self.page.width or 1280) < 1100
        items = [(ft.Icons.SPACE_DASHBOARD_OUTLINED, "Сегодня", 0),
                 (ft.Icons.CALENDAR_MONTH_OUTLINED, "Календарь", 1),
                 (ft.Icons.CHECKLIST, "Привычки", 2),
                 (ft.Icons.STICKY_NOTE_2_OUTLINED, "Заметки", 3)]
        def item(icon, label, idx):
            active = self.tab == idx
            return ft.Container(content=ft.Row([
                ft.Icon(icon, size=22, color=C["accent_text"] if active else C["text_sec"]),
                *([] if compact else [ft.Text(label, color=C["accent_text"] if active else C["text_sec"], size=14)])
            ], spacing=12), height=48, padding=12, border_radius=12,
                bgcolor=C["accent"] if active else None, tooltip=label,
                on_click=lambda e: self._switch(idx))
        return ft.Container(width=80 if compact else 224, bgcolor=C["nav"], padding=16,
            border=ft.Border(right=ft.BorderSide(1,C["border"])),
            content=ft.Column([
                ft.Row([ft.Container(content=ft.Text("M",size=22,color="#FFFFFF"),
                    bgcolor=C["accent"],width=44,height=44,border_radius=14,alignment=ft.Alignment(0,0)),
                    *([] if compact else [ft.Text("Mue",size=24,weight=ft.FontWeight.BOLD,color=C["text"])])]),
                ft.Container(height=24),
                *([] if compact else [ft.Text("МОЙ ДЕНЬ", size=11,color=C["text_sec"])]),
                *[item(*x) for x in items], ft.Container(expand=True),
                item(ft.Icons.SETTINGS_OUTLINED,"Настройки",4),
                ft.IconButton(icon=ft.Icons.LIGHT_MODE_OUTLINED if self.dark else ft.Icons.DARK_MODE_OUTLINED,
                    tooltip="Переключить тему",icon_color=C["accent_2"],
                    on_click=lambda e: self.set_theme_pref("light" if self.dark else "dark")),
            ],expand=True,spacing=8))

    def _toolbar(self):
        C = self.C()
        def search(e):
            self.event_query = e.control.value or ""
            self.tab = 0
            self.refresh()
        return ft.Container(height=76,padding=ft.padding.symmetric(horizontal=16 if self.is_mobile() else 28),
            bgcolor=C["nav"],border=ft.Border(bottom=ft.BorderSide(1,C["border"])),
            content=ft.Row([
                ft.TextField(value=self.event_query,hint_text="Поиск в расписании · Enter", expand=True,
                    prefix_icon=ft.Icons.SEARCH,border_radius=14,height=46,text_size=14,
                    bgcolor=C["surface"],border_color=C["border"],color=C["text"],on_submit=search),
                ft.IconButton(icon=ft.Icons.MIC_OUTLINED,tooltip="Кэтнисс · голосовой помощник",
                    icon_color=C["text_sec"],on_click=self._on_mic_click),
                *([] if self.is_mobile() else [ft.Container(content=ft.Text("Я",color=C["accent_2"]),
                    width=40,height=40,border_radius=20,bgcolor=C["accent_soft"],alignment=ft.Alignment(0,0),
                    tooltip="Настройки профиля",on_click=lambda e:self._switch(4))]),
            ],spacing=12))

    def refresh(self):
        self.page.controls.clear()
        self._content_host = ft.Container(expand=True)
        self.dark = self._resolve_dark()
        self._shell = self._build_shell()
        self.page.bgcolor = self.C()["bg"]
        self.page.theme_mode = ft.ThemeMode.DARK if self.dark else ft.ThemeMode.LIGHT
        self.page.add(self._shell)
        self._render_body()

    def _render_body(self):
        try:
            self._content_host.content = self._tab_content()
        except Exception as ex:
            C = self.C()
            self._content_host.content = ft.Column(
                [
                    ft.Text(self.t("error_title"), size=18, color=C["danger"], weight=ft.FontWeight.W_500),
                    ft.Text(str(ex), size=14, color=C["text_sec"], selectable=True),
                ],
                spacing=8,
            )
        self.page.update()

    # ── Desktop: top navigation ─────────────────
    def _top_nav(self):
        C = self.C()
        tabs = [
            (self.t("today"), 0),
            (self.t("calendar"), 1),
            (self.t("habits"), 2),
            (self.t("notes"), 3),
            (self.t("settings"), 4),
        ]

        def tab_chip(name: str, idx: int):
            active = self.tab == idx
            return ft.Container(
                content=ft.Text(
                    name,
                    size=14,
                    weight=ft.FontWeight.W_500,
                    color=C["accent_text"] if active else C["text_sec"],
                ),
                padding=ft.padding.symmetric(horizontal=14, vertical=8),
                border_radius=999,
                bgcolor=C["accent"] if active else None,
                on_click=lambda e, i=idx: self._switch(i),
            )

        logo = ft.Row(
            [
                ft.Container(
                    content=ft.Text("M", size=16, weight=ft.FontWeight.W_500, color=C["accent_text"]),
                    width=36,
                    height=36,
                    border_radius=12,
                    bgcolor=C["accent"],
                    alignment=ft.Alignment(0, 0),
                ),
                ft.Text("Mue", size=18, weight=ft.FontWeight.W_500, color=C["text"]),
            ],
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        center = ft.Row([tab_chip(n, i) for n, i in tabs], spacing=4)

        right = ft.Row(
            [
                self._voice_status,
                ft.IconButton(
                    icon=ft.Icons.MIC_OUTLINED,
                    icon_size=22,
                    icon_color=C["text_sec"],
                    tooltip="Кэтнисс",
                    on_click=self._on_mic_click,
                ),
                ft.IconButton(
                    icon=ft.Icons.NOTIFICATIONS_NONE_ROUNDED,
                    icon_size=22,
                    icon_color=C["text_sec"],
                    tooltip=self.t("notifications"),
                    on_click=lambda e: self._switch(4),
                ),
                ft.Container(
                    content=ft.Text("U", size=13, weight=ft.FontWeight.W_500, color=C["accent_text"]),
                    width=36,
                    height=36,
                    border_radius=999,
                    bgcolor=C["accent"],
                    alignment=ft.Alignment(0, 0),
                    tooltip=self.t("profile"),
                    on_click=lambda e: self._switch(4),
                ),
            ],
            spacing=4,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        return ft.Container(
            content=ft.Row(
                [logo, ft.Container(expand=True), center, ft.Container(expand=True), right],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=C["nav"],
            padding=ft.padding.symmetric(horizontal=24, vertical=12),
            border=ft.Border(bottom=ft.BorderSide(1, C["border"])),
        )

    # ── Mobile: bottom navigation ───────────────
    def _bottom_nav(self):
        C = self.C()
        items = [
            (ft.Icons.TODAY_OUTLINED, ft.Icons.TODAY, self.t("today"), 0),
            (ft.Icons.CALENDAR_MONTH_OUTLINED, ft.Icons.CALENDAR_MONTH, self.t("calendar"), 1),
            (ft.Icons.CHECKLIST_OUTLINED, ft.Icons.CHECKLIST, self.t("habits"), 2),
            (ft.Icons.STICKY_NOTE_2_OUTLINED, ft.Icons.STICKY_NOTE_2, self.t("notes"), 3),
            (ft.Icons.SETTINGS_OUTLINED, ft.Icons.SETTINGS, self.t("settings"), 4),
        ]

        def item(icon_out, icon_fill, label, idx):
            active = self.tab == idx
            return ft.Container(
                content=ft.Column(
                    [
                        ft.Icon(
                            icon_fill if active else icon_out,
                            size=22,
                            color=C["accent_text"] if active else C["text_muted"],
                        ),
                        ft.Text(
                            label,
                            size=11,
                            weight=ft.FontWeight.W_500 if active else ft.FontWeight.W_400,
                            color=C["accent_text"] if active else C["text_muted"],
                        ),
                    ],
                    spacing=2,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    tight=True,
                ),
                expand=True,
                padding=ft.padding.symmetric(vertical=8),
                border_radius=20,
                bgcolor=C["accent"] if active else None,
                alignment=ft.Alignment(0, 0),
                on_click=lambda e, i=idx: self._switch(i),
            )

        return ft.Container(
            content=ft.Row(
                [item(*x) for x in items],
                spacing=0,
            ),
            bgcolor=C["nav"],
            padding=ft.padding.only(left=8, right=8, top=4, bottom=8),
            border=ft.Border(top=ft.BorderSide(1, C["border"])),
        )

    def _switch(self, idx):
        self.tab = idx
        self.refresh()

    def _toggle_theme(self, e=None):
        # cycle light → dark → system
        order = ["light", "dark", "system"]
        try:
            i = order.index(self.theme_pref)
        except ValueError:
            i = 0
        self.theme_pref = order[(i + 1) % 3]
        self.db.set_setting("theme", self.theme_pref)
        self.dark = self._resolve_dark()
        self.refresh()

    def set_theme_pref(self, pref: str):
        self.theme_pref = pref
        self.db.set_setting("theme", pref)
        self.dark = self._resolve_dark()
        self.refresh()

    def _toggle_lang(self, e=None):
        self.lang = "ru" if self.lang == "en" else "en"
        self.db.set_setting("lang", self.lang)
        self.refresh()

    def _tab_content(self):
        if self.tab == 0:
            return build_today(self)
        if self.tab == 1:
            return build_calendar(self)
        if self.tab == 2:
            return build_habits(self)
        if self.tab == 3:
            return build_notes(self)
        return build_settings(self)

    def _on_mic_click(self, e=None):
        if self.katniss.listening:
            return
        self._show_voice_feedback("Слушаю…")

        def on_result(text):
            async def apply():
                self._show_voice_feedback("Услышала: " + text)
                reply = self.katniss.process(text)
                self.katniss.speak(reply)
            self.page.run_task(apply)

        def on_error(msg):
            async def apply():
                self._show_voice_feedback(msg)
            self.page.run_task(apply)

        self.katniss.listen_once(on_result, on_error)


def main(page: ft.Page):
    DayApp(page)


def run():
    ft.app(target=main)
