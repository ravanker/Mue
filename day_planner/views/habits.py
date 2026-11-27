"""Habits tab: monthly grid + create/delete habits."""
from __future__ import annotations

from datetime import date
import calendar as pycal
from typing import TYPE_CHECKING

import flet as ft

from ..constants import HABIT_COLORS
from ..theme import colors, soft_shadow, glow_shadow, card_gradient

if TYPE_CHECKING:
    from ..app import DayApp


def build_habits(app: "DayApp") -> ft.Control:
    C = app.C()
    year, month = app.habits_month.year, app.habits_month.month
    days_in = pycal.monthrange(year, month)[1]
    start = date(year, month, 1)
    end = date(year, month, days_in)
    logs = app.db.get_habit_logs_for_range(start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d"))
    habits = app.db.get_habits()
    today = date.today()
    fs = app.fs

    nav = ft.Row([
        ft.Text(app.t("habits"), size=fs(24), weight=ft.FontWeight.BOLD, color=C["text"]),
    ])
    month_nav = ft.Row([
        ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, on_click=lambda e: _shift_habits_month(app, -1)),
        ft.Text(f"{app._month_name(month)} {year}", size=fs(15), weight=ft.FontWeight.BOLD, color=C["text"]),
        ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, on_click=lambda e: _shift_habits_month(app, 1)),
        ft.TextButton(app.t("today"), on_click=lambda e: _habits_go_today(app)),
        ft.Container(expand=True),
        ft.ElevatedButton(app.t("new_habit"), bgcolor=C["accent"], color=C["accent_text"], on_click=lambda e: _habit_dialog(app)),
    ])
    month_nav.wrap = True
    hint = ft.Text(app.t("mark_on_today"), size=fs(11), color=C["text_sec"])

    day_w = 22
    name_w = 110
    pct_w = 40
    header_cells: list[ft.Control] = [
        ft.Container(width=name_w),
        *[
            ft.Container(
                content=ft.Text(
                    str(d),
                    size=fs(9),
                    color=C["accent"] if (year == today.year and month == today.month and d == today.day) else C["text_sec"],
                    text_align=ft.TextAlign.CENTER,
                ),
                width=day_w,
                alignment=ft.Alignment(0, 0),
            )
            for d in range(1, days_in + 1)
        ],
    ]
    header_cells.append(ft.Container(width=pct_w, content=ft.Text("%", size=fs(10), color=C["text_sec"], text_align=ft.TextAlign.CENTER)))
    rows: list[ft.Control] = [ft.Row(header_cells, spacing=1)]

    for h in habits:
        hid = h["id"]
        color = h["color"] or HABIT_COLORS[0]
        cells: list[ft.Control] = [ft.Container(
            content=ft.Text(h["title"], size=fs(12), color=C["text"], overflow=ft.TextOverflow.ELLIPSIS),
            width=name_w,
        )]
        done_cnt = past = 0
        for d in range(1, days_in + 1):
            ds = f"{year}-{month:02d}-{d:02d}"
            done = (hid, ds) in logs
            future = date(year, month, d) > today
            if not future:
                past += 1
                if done:
                    done_cnt += 1
            cells.append(ft.Container(
                width=day_w, height=day_w, border_radius=5,
                bgcolor=color if done else None,
                border=ft.border.all(1, color if done else C["border"]),
                opacity=0.3 if future else 1,
                shadow=glow_shadow(color, 8, 0.35) if done else None,
            ))
        pct = int(100 * done_cnt / past) if past else 0
        cells.append(ft.Container(
            width=pct_w,
            content=ft.Text(f"{pct}%", size=fs(11), color=C["text_sec"], text_align=ft.TextAlign.CENTER),
            alignment=ft.Alignment(0, 0),
        ))
        cells.append(ft.IconButton(
            icon=ft.Icons.CLOSE, icon_size=14, icon_color=C["danger"],
            on_click=lambda e, i=hid: _del_habit(app, i),
        ))
        rows.append(ft.Row(cells, spacing=1))

    if not habits:
        rows.append(ft.Text(app.t("no_habits"), size=fs(13), color=C["text_sec"]))

    grid = ft.Container(
        content=ft.Row([ft.Column(rows, spacing=8)], scroll=ft.ScrollMode.AUTO),
        gradient=card_gradient(app.dark), border_radius=28,
        border=ft.border.all(1, C["border"]), shadow=soft_shadow(app.dark),
        padding=20,
    )

    done_today = sum(1 for h in habits if app.db.is_habit_done(h["id"], today.strftime("%Y-%m-%d")))
    summary = ft.Container(
        content=ft.Text(
            f"{app.t('today')}  {done_today} / {len(habits)}",
            size=fs(14), weight=ft.FontWeight.BOLD, color=C["text"],
        ),
        gradient=card_gradient(app.dark), border_radius=20,
        border=ft.border.all(1, C["border"]), shadow=soft_shadow(app.dark), padding=14,
    )
    return ft.Column([nav, month_nav, hint, grid, summary], spacing=16, expand=True, scroll=ft.ScrollMode.AUTO)


def _shift_habits_month(app: "DayApp", delta: int):
    m = app.habits_month.month + delta
    y = app.habits_month.year
    if m < 1:
        m, y = 12, y - 1
    elif m > 12:
        m, y = 1, y + 1
    app.habits_month = app.habits_month.replace(year=y, month=m, day=1)
    app._render_body()


def _habits_go_today(app: "DayApp"):
    app.habits_month = date.today().replace(day=1)
    app._render_body()


def _del_habit(app: "DayApp", hid: int):
    app.confirm_delete("Удалить привычку и историю?", lambda: app.db.delete_habit(hid))


def _habit_dialog(app: "DayApp", e=None):
    C = app.C()
    title_f = ft.TextField(label=app.t("name"), border_radius=12, autofocus=True, color=C["text"])
    color_val = {"v": HABIT_COLORS[0]}
    color_row = ft.Row(spacing=6)

    def pick(c: str) -> None:
        color_val["v"] = c
        for ctrl in color_row.controls:
            if isinstance(ctrl, ft.Container):
                ctrl.border = ft.border.all(3 if ctrl.data == c else 0, C["text"])
        app.page.update()

    for c in HABIT_COLORS:
        color_row.controls.append(ft.Container(
            width=28, height=28, border_radius=14, bgcolor=c, data=c,
            border=ft.border.all(3 if c == color_val["v"] else 0, C["text"]),
            shadow=glow_shadow(c, 10, 0.4),
            on_click=lambda e, col=c: pick(col),
        ))

    def save(ev=None):
        t = (title_f.value or "").strip()
        if t:
            app.db.add_habit(t, color_val["v"])
        app._close_dialog(dialog)
        app._render_body()

    dialog = ft.AlertDialog(
        modal=True, title=ft.Text(app.t("new_habit")),
        content=ft.Column([title_f, ft.Text(app.t("color"), size=13, color=C["text_sec"]), color_row],
                          tight=True, spacing=10, width=320),
        actions=[
            ft.TextButton(app.t("cancel"), on_click=lambda e: app._close_dialog(dialog)),
            ft.ElevatedButton(app.t("add"), bgcolor=C["accent"], color=C["accent_text"], on_click=save),
        ],
        bgcolor=C["surface"], shape=ft.RoundedRectangleBorder(radius=20),
    )
    app.page.overlay.append(dialog)
    dialog.open = True
    app.page.update()
