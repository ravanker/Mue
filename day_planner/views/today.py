"""A bounded six-widget dashboard and shared event editor."""

from __future__ import annotations

from datetime import datetime, timedelta

import flet as ft

from ..config import LEGEND, accent_gradient, fmt_date
from ..task_data import filter_tasks
from .dashboard import compose
from .event_editor import open_event_dialog
from .task_editor import edit_task as _add_todo_dialog
from .task_editor import task_list
from .ui import empty, icon_button, label, primary, scroll_items, widget


def event_row(app, row, show_date=False):
    C = app.C()
    tag = LEGEND.get(row["tag"]) or C["accent"] or "#60A5FA"
    when = (
        fmt_date(row.get("occ_date", row["date"])) + " · "
        if isinstance(row, dict) and show_date
        else ""
    )
    return ft.Container(
        height=52,
        padding=ft.padding.symmetric(horizontal=10, vertical=4),
        border_radius=12,
        bgcolor=ft.Colors.with_opacity(0.1, tag),
        border=ft.Border(left=ft.BorderSide(3, tag)),
        content=ft.Row(
            [
                ft.Container(content=label(app, row["time"], 13, bold=True), width=45),
                ft.Container(
                    expand=True,
                    on_click=lambda e: open_event_dialog(app, row, row["date"]),
                    content=ft.Column(
                        [
                            label(
                                app,
                                row["title"],
                                13,
                                bold=True,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                            label(app, when + app.t("cat_" + row["tag"]), 11, True, max_lines=1),
                        ],
                        spacing=3,
                        tight=True,
                    ),
                ),
                icon_button(
                    app,
                    ft.Icons.EDIT_OUTLINED,
                    app.t("edit_event"),
                    lambda e: open_event_dialog(app, row, row["date"]),
                ),
            ],
            spacing=8,
        ),
    )


def completed_by_weekday(rows, today, timezone):
    """Count currently completed tasks using local completion dates.

    Tasks reopened or deleted no longer count. Older records without a
    completion timestamp are intentionally excluded.
    """
    from datetime import timezone as utc_timezone

    week_start = today - timedelta(days=today.weekday())
    counts = [0] * 7
    for row in rows:
        if not row["done"] or not row["completed_at"]:
            continue
        try:
            stamp = datetime.fromisoformat(row["completed_at"].replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=utc_timezone.utc)
            local_day = stamp.astimezone(timezone).date()
            index = (local_day - week_start).days
            if 0 <= index < 7:
                counts[index] += 1
        except (TypeError, ValueError):
            continue
    return counts


def build_today(app):
    from .dashboard import restore_menu
    from .live_widgets import currency_widget, weather_widget

    C = app.C()
    today = app.db.today()
    ds = today.isoformat()
    width = (app.page.width or 1440) - (
        32 if app.is_mobile() else (270 if app.is_desktop() else 134)
    )
    height = max(240, (app.page.height or 900) - 220 - (60 if app.is_mobile() else 0))
    columns = 4 if width >= 1440 else 3 if width >= 1020 else 2 if width >= 660 else 1
    app.live_hosts = {}
    head = ft.Row(
        [
            ft.Column(
                [
                    label(app, app.w("Добрый день", "Hello"), 24, bold=True),
                    label(
                        app, app._weekday_full(today) + " " + today.strftime("%d.%m.%Y"), 12, True
                    ),
                ],
                spacing=1,
                expand=True,
            ),
            *([restore_menu(app)] if app.state.dashboard.editing else []),
        ],
        height=58,
    )

    def schedule():
        events = app.db.get_events_for_date(ds)
        return widget(
            app,
            ft.Icons.CALENDAR_TODAY,
            scroll_items(
                app,
                "schedule",
                events,
                lambda r: event_row(app, r),
                empty(
                    app,
                    "Сегодня свободно",
                    "Добавьте событие",
                    lambda e: open_event_dialog(app, None, ds),
                ),
            ),
            [
                icon_button(
                    app,
                    ft.Icons.ADD,
                    "Добавить событие",
                    lambda e: open_event_dialog(app, None, ds),
                )
            ],
        )

    def tasks():
        todos = filter_tasks(app.db.get_todos(), app.state.dashboard.todo_filter, ds)

        def change(e):
            app.state.dashboard.todo_filter = e.control.value
            app._render_body()

        filters = ft.Dropdown(
            value=app.state.dashboard.todo_filter,
            border_radius=12,
            bgcolor=C["surface_2"],
            border_color=C["border"],
            color=C["text"],
            content_padding=8,
            options=[
                ft.dropdown.Option(k, v)
                for k, v in [
                    ("open", "В работе"),
                    ("today", "Сегодня"),
                    ("overdue", "Просрочены"),
                    ("undated", "Без срока"),
                    ("done", "Готово"),
                    ("all", "Все"),
                ]
            ],
            on_change=change,
        )

        def row(r):

            def toggle(e):
                app.db.toggle_todo(r["id"], e.control.value)
                app._render_body()

            return ft.Row(
                [
                    ft.Checkbox(value=bool(r["done"]), on_change=toggle, active_color=C["accent"]),
                    label(
                        app,
                        ("↳ " if r["parent_id"] else "")
                        + r["text"]
                        + (" · " + fmt_date(r["due_date"]) if r["due_date"] else ""),
                        13,
                        muted=bool(r["done"]),
                        expand=True,
                        max_lines=2,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                    icon_button(
                        app,
                        ft.Icons.EDIT_OUTLINED,
                        "Изменить задачу",
                        lambda e: _add_todo_dialog(app, row=r),
                    ),
                ],
                spacing=2,
            )

        done, total = app.db.todo_stats()
        progress = done / total if total else 0
        body = ft.Column(
            [
                ft.Row(
                    [
                        label(app, f"{done} из {total} выполнено", 12, True, expand=True),
                        label(app, f"{round(progress * 100)}%", 12, bold=True),
                    ]
                ),
                ft.ProgressBar(value=progress, color=C["accent"], bgcolor=C["border"], height=5),
                filters,
                scroll_items(
                    app, "tasks", todos, row, empty(app, "Задач пока нет", "Добавьте первое дело")
                ),
            ],
            expand=True,
            spacing=10,
        )
        return widget(
            app,
            ft.Icons.TASK_ALT,
            body,
            [
                icon_button(app, ft.Icons.OPEN_IN_NEW, "Все задачи", lambda e: task_list(app)),
                icon_button(app, ft.Icons.ADD, "Добавить задачу", lambda e: _add_todo_dialog(app)),
            ],
            tone="blue",
        )

    def focus():
        sec = app.focus_seconds()
        size = 104
        timer = label(app, f"{sec // 60:02}:{sec % 60:02}", 30, bold=True)
        ring = ft.ProgressRing(
            app.focus_timer.progress,
            width=size,
            height=size,
            stroke_width=5,
            color=C["accent_2"],
            bgcolor=C["border"],
        )
        app._timer_control = timer
        app._timer_ring = ring
        display = ft.Stack(
            [
                ring,
                ft.Container(content=timer, width=size, height=size, alignment=ft.Alignment(0, 0)),
            ],
            width=size,
            height=size,
        )
        duration = ft.PopupMenuButton(
            icon=ft.Icons.TUNE,
            tooltip="Длительность",
            items=[
                ft.PopupMenuItem(text=f"{m} минут", on_click=lambda e, m=m: app.focus_reset(m))
                for m in (5, 25, 50)
            ],
        )
        body = ft.Column(
            [
                ft.Container(content=display, alignment=ft.Alignment(0, 0)),
                ft.Row(
                    [
                        primary(
                            app,
                            "Пауза" if app.focus_timer.running else "Начать",
                            app.focus_toggle,
                            ft.Icons.PAUSE if app.focus_timer.running else ft.Icons.PLAY_ARROW,
                        ),
                        icon_button(
                            app, ft.Icons.RESTART_ALT, "Сбросить", lambda e: app.focus_reset()
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
            ],
            spacing=16,
            scroll=ft.ScrollMode.HIDDEN,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
            expand=True,
        )
        return widget(app, ft.Icons.TIMELAPSE, body, [duration], tone="pink")

    def habits():
        from .habits import mark_habit, pastel

        items = [
            h
            for h in app.db.get_habits()
            if app.db.habit_due(h["id"], ds)
            and (h["schedule_kind"] != "quota" or app.db.habit_week_count(h["id"]) < h["quota"])
        ]

        def row(h):
            done = app.db.is_habit_done(h["id"], ds)
            return ft.Row(
                [
                    ft.IconButton(
                        ft.Icons.CHECK_CIRCLE if done else ft.Icons.RADIO_BUTTON_UNCHECKED,
                        icon_color=pastel(h["color"]),
                        tooltip="Отметить сегодня",
                        on_click=lambda e: mark_habit(app, h["id"], ds),
                    ),
                    label(app, h["title"], 14, expand=True),
                    label(app, str(app.db.get_habit_streak(h["id"])) + " дн.", 11, True),
                ],
                spacing=6,
            )

        return widget(
            app,
            ft.Icons.CHECKLIST,
            scroll_items(
                app, "habits", items, row, empty(app, "Всё выполнено", "Приятного отдыха")
            ),
            [icon_button(app, ft.Icons.OPEN_IN_NEW, "Открыть привычки", lambda e: app._switch(2))],
            tone="teal",
        )

    def upcoming():
        items = app.db.get_events_in_range(ds, (today + timedelta(days=14)).isoformat())
        now = app.db.now().strftime("%H:%M")
        items = sorted(
            [r for r in items if r["occ_date"] > ds or r["time"] >= now],
            key=lambda r: (r["occ_date"], r["time"]),
        )
        return widget(
            app,
            ft.Icons.UPCOMING_OUTLINED,
            scroll_items(
                app,
                "upcoming",
                items,
                lambda r: event_row(app, r, True),
                empty(app, "Нет ближайших событий", "Планы на следующие 14 дней"),
            ),
            [
                icon_button(
                    app, ft.Icons.ARROW_FORWARD, "Открыть календарь", lambda e: app._switch(1)
                )
            ],
            tone="blue",
        )

    def weekly_progress():
        counts = completed_by_weekday(app.db.get_todos(), today, app.db.now().tzinfo)
        peak = max(counts, default=0)
        bars = []
        for i, count in enumerate(counts):
            bars.append(
                ft.Column(
                    [
                        label(app, str(count), 11, True),
                        ft.Container(
                            width=24,
                            height=max(4, round(75 * count / peak)) if peak else 4,
                            border_radius=8,
                            gradient=accent_gradient(app.dark),
                        ),
                        label(app, app._weekday_names()[i], 11, True),
                    ],
                    alignment=ft.MainAxisAlignment.END,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4,
                )
            )
        return widget(
            app,
            ft.Icons.BAR_CHART,
            ft.Column(
                [
                    label(app, f"Выполнено за неделю: {sum(counts)}", 13, True),
                    ft.Row(
                        bars,
                        alignment=ft.MainAxisAlignment.SPACE_AROUND,
                        vertical_alignment=ft.CrossAxisAlignment.END,
                        expand=True,
                    ),
                ],
                expand=True,
                spacing=4,
            ),
        )

    def free_time():
        busy = []
        for r in app.db.get_events_in_range((today - timedelta(days=1)).isoformat(), ds):
            start = datetime.fromisoformat(r["occ_date"] + "T" + r["time"])
            end = start + timedelta(minutes=r["duration"])
            base = datetime.combine(today, datetime.min.time())
            a = max(360, int((start - base).total_seconds() / 60))
            b = min(1440, int((end - base).total_seconds() / 60))
            if b > a:
                busy.append((a, b))
        cursor = max(360, app.db.now().hour * 60 + app.db.now().minute)
        windows = []
        for a, b in sorted(busy):
            if a - cursor >= 30:
                windows.append((cursor, a))
            cursor = max(cursor, b)
        if 1440 - cursor >= 30:
            windows.append((cursor, 1440))

        def row(slot):
            a, b = slot
            clock = f"{a // 60:02}:{a % 60:02}"
            end = f"{b // 60:02}:{b % 60:02}"

            def add(e):
                app.state.voice.event_time = clock
                open_event_dialog(app, None, ds)

            return ft.TextButton(
                content=ft.Row(
                    [
                        label(app, clock + " — " + end, 17, bold=True, expand=True),
                        label(app, f"{b - a} мин", 12, True),
                        ft.Icon(ft.Icons.ADD, size=18),
                    ]
                ),
                on_click=add,
            )

        return widget(
            app,
            ft.Icons.FREE_BREAKFAST_OUTLINED,
            scroll_items(
                app,
                "free",
                windows,
                row,
                empty(app, "День занят", "Свободных окон от 30 минут нет"),
            ),
            tone="teal",
        )

    factories = {
        "schedule": schedule,
        "tasks": tasks,
        "focus": focus,
        "habits": habits,
        "upcoming": upcoming,
        "progress": weekly_progress,
        "weather": lambda: weather_widget(app),
        "currency": lambda: currency_widget(app),
        "free_time": free_time,
    }
    grid, count = compose(app, factories, columns, width, height)

    def turn(i):
        app.state.dashboard.page = i
        app._render_body()

    pager = (
        ft.Row(
            [
                ft.IconButton(
                    ft.Icons.CIRCLE,
                    icon_size=9,
                    width=28,
                    height=28,
                    tooltip=f"Страница {i + 1}",
                    icon_color=C["accent_2"] if i == app.state.dashboard.page else C["border"],
                    on_click=lambda e, i=i: turn(i),
                )
                for i in range(count)
            ],
            height=28,
            alignment=ft.MainAxisAlignment.CENTER,
        )
        if count > 1
        else ft.Container(height=28)
    )
    return ft.Column([head, grid, pager], spacing=12, expand=True)
