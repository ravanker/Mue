"""Calendar tab: month grid + day details."""
from __future__ import annotations

from datetime import date
import calendar as pycal
from typing import TYPE_CHECKING, Optional

import flet as ft

from ..constants import LEGEND
from ..theme import soft_shadow, glow_shadow, accent_gradient, card_gradient
from .components import event_hour_row
from .today import open_event_dialog

if TYPE_CHECKING:
    from ..app import DayApp


def build_calendar(app: "DayApp") -> ft.Control:
    C = app.C()
    first = app.cal_month
    year, month = first.year, first.month
    days_in = pycal.monthrange(year, month)[1]
    start_wd = first.weekday()
    day_tags = app.db.get_event_tags_for_month(year, month, tag_filter=app.active_tags)
    today = date.today()
    fs = app.fs
    desktop = app.is_desktop()

    legend_items: list[ft.Control] = [
        ft.Container(
            content=ft.Row(
                [
                    ft.Container(
                        width=12, height=12, border_radius=4, bgcolor=col,
                        shadow=glow_shadow(col, 10, 0.5),
                    ),
                    ft.Text(app.t(f"cat_{name}"), size=fs(12), color=C["text"]),
                ],
                spacing=6,
                tight=True,
            ),
            padding=ft.padding.symmetric(horizontal=8, vertical=5),
            border_radius=12,
            bgcolor=C["surface_2"],
        )
        for name, col in LEGEND.items()
    ]
    legend = ft.Row(legend_items, spacing=6, wrap=False, scroll=ft.ScrollMode.AUTO)

    nav = ft.Row(
        [
            ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, on_click=lambda e: _shift_month(app, -1)),
            ft.Text(
                f"{app._month_name(month)} {year}",
                size=fs(18),
                weight=ft.FontWeight.BOLD,
                color=C["text"],
            ),
            ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, on_click=lambda e: _shift_month(app, 1)),
            ft.Container(expand=True),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    headers = ft.Row(
        [
            ft.Container(
                content=ft.Text(d, size=fs(12), color=C["text_sec"], text_align=ft.TextAlign.CENTER),
                expand=True,
                alignment=ft.Alignment(0, 0),
            )
            for d in app._weekday_names()
        ]
    )

    cells: list[ft.Control] = [ft.Container(expand=True, height=58) for _ in range(start_wd)]
    for day in range(1, days_in + 1):
        key = f"{year}-{month:02d}-{day:02d}"
        is_today = day == today.day and month == today.month and year == today.year
        is_sel = key == app.selected_day
        tags = day_tags.get(key, [])

        cell_grad: Optional[ft.LinearGradient] = None
        bg: Optional[str] = None
        border: Optional[ft.Border] = None
        tc: str = C["text"]

        if is_sel:
            bg, tc = C["accent_soft"], C["text"]
            border = ft.border.all(2, C["accent"])
        elif is_today:
            bg, tc, border = C["accent"], "#FFFFFF", None
        elif tags:
            tag_colors = [LEGEND.get(tg, C["accent"]) for tg in tags[:4]]
            # LEGEND values are always str; keep type checkers happy
            tag_colors_str: list[str] = [c if isinstance(c, str) else C["accent"] for c in tag_colors]
            if len(tag_colors_str) == 1:
                bg = ft.Colors.with_opacity(0.35, tag_colors_str[0])
            else:
                cell_grad = ft.LinearGradient(
                    begin=ft.Alignment(-1, -1),
                    end=ft.Alignment(1, 1),
                    colors=[ft.Colors.with_opacity(0.45, c) for c in tag_colors_str],
                )
            tc = C["text"]
        # else: defaults already set

        if is_sel or is_today:
            cell_grad = None

        cells.append(
            ft.Container(
                content=ft.Text(
                    str(day),
                    size=fs(14),
                    weight=ft.FontWeight.BOLD if (is_today or is_sel or tags) else None,
                    color=tc,
                ),
                expand=True,
                height=58,
                border_radius=14,
                bgcolor=bg,
                gradient=cell_grad,
                border=border,
                alignment=ft.Alignment(0, 0),
                shadow=glow_shadow(C["accent"], 12, 0.3) if is_today else None,
                on_click=lambda e, d=day, k=key: _select_day(app, d, k),
            )
        )

    rows: list[ft.Control] = []
    for i in range(0, len(cells), 7):
        chunk: list[ft.Control] = list(cells[i : i + 7])
        while len(chunk) < 7:
            chunk.append(ft.Container(expand=True, height=58))
        rows.append(ft.Row(chunk, spacing=4))

    grid = ft.Container(
        content=ft.Column([headers, *rows], spacing=6),
        gradient=card_gradient(app.dark),
        border_radius=28,
        border=ft.border.all(1, C["border"]),
        shadow=soft_shadow(app.dark),
        padding=16,
        expand=True,
    )

    detail_title = app.t("select_day")
    day_events = []
    if app.selected_day:
        d = int(app.selected_day.split("-")[2])
        detail_title = f"{d:02d}.{month:02d}.{year}"
        day_events = app.db.get_events_for_date(
            app.selected_day, tag_filter=app.active_tags, query=app.event_query
        )

    if desktop:
        event_controls: list[ft.Control] = [
            event_hour_row(
                r,
                app.dark,
                lambda row: open_event_dialog(app, row, row["date"]),
                lambda row: _delete_event(app, row),
                fs=fs(13),
            )
            for r in day_events
        ]
        if not event_controls:
            event_controls = [ft.Text(app.t("no_plans"), size=fs(13), color=C["text_sec"])]

        add_btn: ft.Control = (
            ft.ElevatedButton(
                app.t("add"),
                bgcolor=C["accent"],
                color=C["accent_text"],
                on_click=lambda e: open_event_dialog(
                    app, None, app.selected_day or date.today().strftime("%Y-%m-%d")
                ),
            )
            if app.selected_day
            else ft.Container()
        )

        details = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(
                                detail_title,
                                size=fs(15),
                                weight=ft.FontWeight.BOLD,
                                color=C["text"],
                            ),
                            ft.Container(expand=True),
                            add_btn,
                        ]
                    ),
                    ft.Container(height=2, gradient=accent_gradient(), border_radius=2),
                    ft.ListView(controls=event_controls, spacing=6, expand=True),
                ],
                spacing=10,
                expand=True,
            ),
            width=340,
            gradient=card_gradient(app.dark),
            border_radius=28,
            border=ft.border.all(1, C["border"]),
            shadow=soft_shadow(app.dark),
            padding=16,
        )
        body: ft.Control = ft.Row([grid, details], spacing=14, expand=True)
    else:
        chips: list[ft.Control] = []
        for r in day_events:
            tag_c = LEGEND.get(r["tag"], C["accent"])
            if not isinstance(tag_c, str):
                tag_c = C["accent"]
            chips.append(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Text(r["time"], size=fs(11), weight=ft.FontWeight.BOLD, color=tag_c),
                            ft.Text(
                                r["title"],
                                size=fs(12),
                                weight=ft.FontWeight.W_600,
                                color=C["text"],
                                max_lines=2,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                        ],
                        spacing=2,
                    ),
                    bgcolor=C["surface_2"],
                    border_radius=12,
                    padding=10,
                    border=ft.Border(left=ft.BorderSide(3, tag_c)),
                    on_click=lambda e, row=r: open_event_dialog(app, row, row["date"]),
                )
            )

        grid_rows: list[ft.Control] = []
        src: list[ft.Control] = chips if chips else [
            ft.Text(app.t("no_plans"), size=fs(13), color=C["text_sec"])
        ]
        for i in range(0, len(src), 3):
            row_chips: list[ft.Control] = list(src[i : i + 3])
            while len(row_chips) < 3 and chips:
                row_chips.append(ft.Container())
            grid_rows.append(
                ft.Row([ft.Container(content=c, expand=True) for c in row_chips], spacing=8)
            )

        add_btn_m: ft.Control = (
            ft.ElevatedButton(
                app.t("add"),
                bgcolor=C["accent"],
                color=C["accent_text"],
                on_click=lambda e: open_event_dialog(
                    app, None, app.selected_day or date.today().strftime("%Y-%m-%d")
                ),
            )
            if app.selected_day
            else ft.Container()
        )

        details = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(
                                detail_title,
                                size=fs(14),
                                weight=ft.FontWeight.BOLD,
                                color=C["text"],
                            ),
                            ft.Container(expand=True),
                            add_btn_m,
                        ]
                    ),
                    ft.ListView(controls=grid_rows, spacing=8, expand=True),
                ],
                spacing=8,
                expand=True,
            ),
            height=200,
            gradient=card_gradient(app.dark),
            border_radius=28,
            border=ft.border.all(1, C["border"]),
            shadow=soft_shadow(app.dark),
            padding=12,
        )
        body = ft.Column([grid, details], spacing=12, expand=True)

    return ft.Column(
        [
            nav,
            ft.Container(content=legend, padding=ft.padding.only(bottom=8)),
            body,
        ],
        spacing=8,
        expand=True,
    )


def _shift_month(app: "DayApp", delta: int) -> None:
    m = app.cal_month.month + delta
    y = app.cal_month.year
    if m < 1:
        m, y = 12, y - 1
    elif m > 12:
        m, y = 1, y + 1
    app.cal_month = app.cal_month.replace(year=y, month=m, day=1)
    app._render_body()


def _select_day(app: "DayApp", day: int, key: str) -> None:
    app.selected_day = key
    app._render_body()


def _delete_event(app: "DayApp", row) -> None:
    app.confirm_delete("Удалить событие?", lambda: app.db.delete_event(row["id"]))
