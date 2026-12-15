"""Shared UI components and dialog management."""

import math

import flet as ft

from ..config import accent_gradient, card_gradient, glow_shadow


def label(app, value, size=14, muted=False, bold=False, **kwargs):
    return ft.Text(
        value,
        size=app.fs(size),
        color=app.C()["text_sec" if muted else "text"],
        weight=ft.FontWeight.W_600 if bold else None,
        **kwargs,
    )


def icon_button(app, icon, tip, callback, accent=False):
    return ft.IconButton(
        icon=icon,
        tooltip=tip,
        on_click=callback,
        icon_size=20,
        icon_color=app.C()["accent_2" if accent else "text_sec"],
        width=44,
        height=44,
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=12),
            overlay_color=ft.Colors.with_opacity(0.15, app.C()["accent"]),
            side={ft.ControlState.FOCUSED: ft.BorderSide(2, app.C()["focus"])},
        ),
    )


def primary(app, title, callback, icon=ft.Icons.ADD):
    return ft.Container(
        border_radius=12,
        gradient=accent_gradient(app.dark),
        shadow=glow_shadow("#FF7724", 16, 0.20 * app.neon()),
        content=ft.TextButton(
            title,
            icon=icon,
            on_click=callback,
            height=42,
            style=ft.ButtonStyle(
                color="#FFFFFF",
                icon_color="#FFFFFF",
                padding=ft.padding.symmetric(horizontal=14),
                shape=ft.RoundedRectangleBorder(radius=12),
            ),
        ),
    )


def panel(app, title, icon, body, actions=None, tone="violet", expand=True):
    C = app.C()
    tint = {
        "pink": "#F89551",
        "blue": "#F8A36D",
        "teal": "#F5A254",
        "violet": "#E7864B",
    }[tone]
    header = []
    if title is not None:
        header = [
            ft.Row(
                [
                    ft.Icon(icon, color=C["accent_2"], size=19),
                    label(app, title, 15, bold=True, expand=True),
                    *(actions or []),
                ],
                height=40,
            )
        ]
    elif actions or icon:
        header = [
            ft.Row(
                [
                    *(
                        [
                            ft.Icon(
                                icon,
                                color=C["accent_2"],
                                size=20,
                                tooltip=getattr(body, "data", None),
                            )
                        ]
                        if icon
                        else []
                    ),
                    ft.Container(expand=True),
                    *(actions or []),
                ],
                height=40,
            )
        ]
    return ft.Container(
        expand=expand,
        padding=16,
        border_radius=22,
        blur=ft.Blur(12, 12) if app.neon() > 0 else None,
        gradient=card_gradient(app.dark, tone) if app.neon() > 0 else None,
        bgcolor=C["surface"],
        border=ft.border.all(1, ft.Colors.with_opacity(0.42, tint) if app.dark else "#FFFFFF"),
        shadow=glow_shadow(tint, 24, (0.10 if app.dark else 0.08) * app.neon()),
        content=ft.Column(
            [*header, ft.Container(content=body, expand=True)], spacing=8, expand=True
        ),
    )


def widget(app, icon, body, actions=None, tone="violet"):
    titles = {
        ft.Icons.CALENDAR_TODAY: "Расписание",
        ft.Icons.TASK_ALT: "Задачи",
        ft.Icons.TIMELAPSE: "Фокус",
        ft.Icons.CHECKLIST: "Привычки",
        ft.Icons.BAR_CHART: "Задачи за неделю",
        ft.Icons.UPCOMING_OUTLINED: "Ближайшие события",
        ft.Icons.FREE_BREAKFAST_OUTLINED: "Свободное время",
    }
    card = panel(app, titles.get(icon), icon, body, actions, tone)
    if app.state.dashboard.editing:
        card.padding = ft.padding.only(left=16, right=16, top=46, bottom=16)
    return card


def scroll_items(app, key, items, make_row, empty_control):
    if not items:
        return empty_control
    return ft.Column(
        [make_row(x) for x in items],
        scroll=ft.ScrollMode.HIDDEN,
        expand=True,
        spacing=8,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )


def advanced(app, controls, title="Дополнительно", expanded=False):
    body = ft.Column(controls, spacing=12, visible=expanded)

    def toggle(e):
        body.visible = not body.visible
        button.icon = ft.Icons.EXPAND_LESS if body.visible else ft.Icons.EXPAND_MORE
        app.page.update()

    button = ft.TextButton(
        title,
        icon=ft.Icons.EXPAND_LESS if expanded else ft.Icons.EXPAND_MORE,
        on_click=toggle,
    )
    return ft.Column([button, body], spacing=8)


def form_body(app, controls, width=480, height=460):
    return ft.Container(
        width=min(width, (app.page.width or 1200) - 72),
        height=min(height, (app.page.height or 900) - 230),
        content=ft.Column(
            [ft.Container(height=6), *controls], spacing=14, scroll=ft.ScrollMode.HIDDEN
        ),
    )


def empty(app, title, hint, callback=None):
    return ft.Container(
        expand=True,
        alignment=ft.Alignment(0, 0),
        content=ft.Column(
            [
                ft.Icon(ft.Icons.AUTO_AWESOME_OUTLINED, color=app.C()["accent_2"], size=26),
                label(app, title, 14, bold=True, text_align=ft.TextAlign.CENTER),
                label(app, hint, 12, True, text_align=ft.TextAlign.CENTER),
                *([ft.TextButton(app.w("Добавить", "Add"), on_click=callback)] if callback else []),
            ],
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=6,
        ),
    )


def paged(app, key, items, capacity, make_row, empty_control):
    """Bounded rows, never a page-level scroll. Every item remains reachable."""
    capacity = max(1, capacity)
    pages = max(1, math.ceil(len(items) / capacity))
    index = min(app.state.dashboard.widget_pages.get(key, 0), pages - 1)
    app.state.dashboard.widget_pages[key] = index

    def turn(delta):
        app.state.dashboard.widget_pages[key] = max(0, min(pages - 1, index + delta))
        app._render_body()

    rows = [make_row(x) for x in items[index * capacity : (index + 1) * capacity]]
    footer = ft.Row(
        [
            label(app, f"{len(items)} " + app.w("записей", "items"), 11, True, expand=True),
            ft.IconButton(
                ft.Icons.CHEVRON_LEFT,
                tooltip=app.w("Назад", "Previous"),
                icon_size=18,
                width=30,
                height=30,
                disabled=index == 0,
                on_click=lambda e: turn(-1),
            ),
            label(app, f"{index + 1} / {pages}", 11, True),
            ft.IconButton(
                ft.Icons.CHEVRON_RIGHT,
                tooltip=app.w("Далее", "Next"),
                icon_size=18,
                width=30,
                height=30,
                disabled=index == pages - 1,
                on_click=lambda e: turn(1),
            ),
        ],
        height=30,
        spacing=2,
    )
    return ft.Column(
        [
            ft.Column(rows, spacing=5, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
            if rows
            else empty_control,
            ft.Container(expand=True),
            footer,
        ],
        spacing=4,
        expand=True,
    )


def field(app, title, value="", **kwargs):
    C = app.C()
    focus = kwargs.pop("on_focus", None)
    blur = kwargs.pop("on_blur", None)

    def on_focus(e):
        app.state.navigation.editing_text = True
        if focus:
            focus(e)

    def on_blur(e):
        app.state.navigation.editing_text = False
        if blur:
            blur(e)

    return ft.TextField(
        on_focus=on_focus,
        on_blur=on_blur,
        label=title,
        value=value,
        color=C["text"],
        text_size=app.fs(14),
        border_radius=12,
        bgcolor=C["surface_2"],
        border_color=C["border"],
        focused_border_color=C["accent_2"],
        cursor_color=C["accent_2"],
        **kwargs,
    )


class DialogManager:
    def __init__(self, app):
        self.app = app
        self.dialogs: list[ft.AlertDialog] = []

    def open(self, dialog):
        app = self.app

        dialog.bgcolor = app.C()["surface"]
        dialog.modal = True
        dialog.shape = ft.RoundedRectangleBorder(radius=24)

        def style(control):
            if isinstance(control, ft.Dropdown):
                control.bgcolor = app.C()["surface_2"]
                control.border_color = app.C()["border"]
                control.border_radius = 12
                control.color = app.C()["text"]

            for child in control._get_children():
                style(child)

        style(dialog)

        self.dialogs.append(dialog)
        app.page.open(dialog)

    def close(self, dialog):
        self.app.state.navigation.editing_text = False

        if dialog in self.dialogs:
            self.dialogs.remove(dialog)

        self.app.page.close(dialog)

    def toast(self, text, action=None, on_action=None):
        app = self.app

        app.page.open(
            ft.SnackBar(
                content=label(app, text, 14),
                bgcolor=app.C()["elevated"],
                behavior=ft.SnackBarBehavior.FLOATING,
                shape=ft.RoundedRectangleBorder(radius=16),
                action=action,
                action_color=app.C()["accent_2"],
                on_action=on_action,
                margin=ft.margin.all(16),
                elevation=5,
            )
        )

    def confirm_delete(self, title, action):
        app = self.app

        def remove(e):
            self.close(dialog)
            action()
            app._render_body()

            if app.db.undo_stack:
                self.toast(
                    "Удалено",
                    "Отменить",
                    lambda e: app.undo(),
                )

        dialog = ft.AlertDialog(
            modal=True,
            title=label(app, title, 20, bold=True),
            content=label(
                app,
                app.w(
                    "Удалить выбранную запись? Удаление записи можно отменить через Ctrl+Z.",
                    "Delete the selected record? Use Ctrl+Z to undo record deletion.",
                ),
            ),
            bgcolor=app.C()["surface"],
            shape=ft.RoundedRectangleBorder(radius=24),
            actions=[
                ft.TextButton(
                    app.t("cancel"),
                    on_click=lambda e: self.close(dialog),
                ),
                ft.TextButton(
                    app.t("delete"),
                    style=ft.ButtonStyle(color=app.C()["danger"]),
                    on_click=remove,
                ),
            ],
        )

        self.open(dialog)
