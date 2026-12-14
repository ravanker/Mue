"""Calendar, agenda and day/week timeline."""

import calendar
from datetime import date, timedelta

import flet as ft

from ..config import LEGEND, fmt_date
from .event_editor import open_event_dialog
from .ui import empty, icon_button, label, panel


def build_calendar(app):
    C = app.C()
    first = app.state.calendar.month
    today = app.db.today()
    selected = (
        date.fromisoformat(app.state.calendar.selected_day)
        if app.state.calendar.selected_day
        else today
    )
    if (selected.year, selected.month) != (first.year, first.month):
        selected = today if (first.year, first.month) == (today.year, today.month) else first
        app.state.calendar.selected_day = selected.isoformat()
    tags = app.db.get_event_tags_for_month(
        first.year, first.month, app.state.calendar.active_tags or None
    )

    def shift(delta):
        month = first.month - 1 + delta
        app.state.calendar.month = date(first.year + month // 12, month % 12 + 1, 1)
        app.state.calendar.selected_day = app.state.calendar.month.isoformat()
        app._render_body()

    def go_today(e):
        app.state.calendar.month = today.replace(day=1)
        app.state.calendar.selected_day = today.isoformat()
        app._render_body()

    header = ft.Row(
        [
            label(app, app.t("calendar"), 26, bold=True, expand=True),
            icon_button(
                app,
                ft.Icons.ADD,
                "Добавить событие",
                lambda e: open_event_dialog(app, None, app.state.calendar.selected_day),
            ),
        ]
    )
    modes = ft.Row(
        [
            ft.TextButton(
                title,
                on_click=lambda e, k=k: set_mode(k),
                style=ft.ButtonStyle(
                    bgcolor=C["accent_soft"] if app.state.calendar.mode == k else None
                ),
            )
            for k, title in [("day", "День"), ("week", "Неделя"), ("month", "Месяц")]
        ]
    )

    def set_mode(k):
        app.state.calendar.mode = k
        app.db.set_setting("calendar_mode", k)
        app._render_body()

    def category(key):
        if key is None:
            app.state.calendar.active_tags = set()
        elif key in app.state.calendar.active_tags:
            app.state.calendar.active_tags.remove(key)
        else:
            app.state.calendar.active_tags.add(key)
        app._render_body()

    chips = ft.Row(
        [
            ft.TextButton(
                "Все",
                on_click=lambda e: category(None),
                style=ft.ButtonStyle(
                    bgcolor=C["accent_soft"] if not app.state.calendar.active_tags else None
                ),
            )
        ]
        + [
            ft.TextButton(
                content=ft.Row(
                    [
                        ft.Container(width=8, height=8, border_radius=4, bgcolor=color),
                        label(app, app.t("cat_" + key), 12),
                    ],
                    spacing=6,
                    tight=True,
                ),
                on_click=lambda e, k=key: category(k),
                style=ft.ButtonStyle(
                    bgcolor=C["accent_soft"] if key in app.state.calendar.active_tags else None,
                    shape=ft.RoundedRectangleBorder(radius=16),
                ),
            )
            for key, color in LEGEND.items()
        ],
        scroll=ft.ScrollMode.HIDDEN,
        spacing=4,
        height=40,
    )
    if app.state.calendar.mode != "month":
        return ft.Column([header, modes, chips, build_timeline(app)], expand=True, spacing=12)
    month_nav = ft.Row(
        [
            icon_button(
                app,
                ft.Icons.CHEVRON_LEFT,
                app.w("Предыдущий месяц", "Previous month"),
                lambda e: shift(-1),
            ),
            label(
                app,
                f"{app._month_name(first.month)} {first.year}",
                18,
                bold=True,
                expand=True,
                text_align=ft.TextAlign.CENTER,
            ),
            icon_button(
                app,
                ft.Icons.CHEVRON_RIGHT,
                app.w("Следующий месяц", "Next month"),
                lambda e: shift(1),
            ),
        ],
        height=44,
    )

    def select(value):
        app.state.calendar.selected_day = value.isoformat()
        app._render_body()

    weeks = calendar.Calendar(0).monthdatescalendar(first.year, first.month)
    week_rows = []
    compact = (app.page.width or 1280) < 900
    for week in weeks:
        cells = []
        for d in week:
            in_month = d.month == first.month
            active = d == selected
            daily = (
                app.db.get_events_for_date(d.isoformat(), app.state.calendar.active_tags or None)
                if in_month
                else []
            )
            content: list[ft.Control] = [label(app, str(d.day), 14, bold=active or d == today)]
            content.append(
                ft.Row(
                    [
                        ft.Container(
                            width=7,
                            height=7,
                            border_radius=4,
                            bgcolor=LEGEND.get(t, C["accent"]),
                            tooltip=app.t("cat_" + t),
                        )
                        for t in tags.get(d.isoformat(), [])
                    ],
                    spacing=4,
                    wrap=True,
                    run_spacing=4,
                )
            )
            date_str = d.isoformat()

            def drop(e, ds=date_str):
                src = app.page.get_control(e.src_id)
                if src:
                    r = dict(src.data)
                    r["_source_date"] = r.get("occ_date", r["date"])
                    r["occ_date"] = ds
                    open_event_dialog(app, r, ds)

            cells.append(
                ft.Container(
                    expand=True,
                    content=ft.DragTarget(
                        group="events",
                        on_accept=drop,
                        content=ft.Container(
                            expand=True,
                            padding=8,
                            border_radius=12,
                            bgcolor=C["accent_soft"] if active else C["surface_2"],
                            border=ft.border.all(
                                2 if active else 1,
                                C["accent_2"] if active else C["border"],
                            ),
                            opacity=1 if in_month else 0.28,
                            tooltip=fmt_date(d)
                            + (f" · {len(daily)} " + app.w("событий", "events") if daily else ""),
                            on_click=(lambda e, d=d: select(d)) if in_month else None,
                            content=ft.Column(content, spacing=3, tight=True),
                        ),
                    ),
                )
            )
        week_rows.append(
            ft.Row(
                cells,
                spacing=6,
                expand=True,
                vertical_alignment=ft.CrossAxisAlignment.STRETCH,
            )
        )
    grid = ft.Column(
        [
            month_nav,
            ft.Row(
                [
                    ft.Container(
                        content=label(app, name, 12, True, text_align=ft.TextAlign.CENTER),
                        expand=True,
                    )
                    for name in app._weekday_names()
                ]
            ),
            *week_rows,
            ft.TextButton(app.w("Вернуться к сегодня", "Back to today"), on_click=go_today),
        ],
        spacing=8,
        expand=True,
    )
    grid_card = panel(app, None, None, grid, tone="violet")
    # Agenda is independent of removed dashboard search and old tag filters.
    events = app.db.get_events_for_date(
        app.state.calendar.selected_day, app.state.calendar.active_tags or None
    )
    agenda = []
    for r in events:
        tag = LEGEND.get(r["tag"], C["accent"])
        agenda.append(
            ft.Draggable(
                group="events",
                data=r,
                content_feedback=label(app, r["title"]),
                content=ft.Container(
                    padding=14,
                    border_radius=14,
                    bgcolor=C["surface_2"],
                    border=ft.Border(left=ft.BorderSide(3, tag)),
                    content=ft.Column(
                        [
                            ft.Row(
                                [
                                    label(app, r["time"], 16, bold=True),
                                    label(
                                        app,
                                        f"{r['duration']} " + app.w("мин", "min"),
                                        12,
                                        True,
                                        expand=True,
                                    ),
                                    icon_button(
                                        app,
                                        ft.Icons.EDIT_OUTLINED,
                                        app.t("edit_event"),
                                        lambda e, r=r: open_event_dialog(app, r, r["date"]),
                                    ),
                                ]
                            ),
                            label(app, r["title"], 16, bold=True),
                            label(app, app.t("cat_" + r["tag"]), 12, True),
                            *([label(app, r["location"], 13, True)] if r["location"] else []),
                            *([label(app, r["description"], 13, True)] if r["description"] else []),
                            *(
                                [
                                    label(
                                        app,
                                        app.w("Повторяющееся событие", "Recurring event"),
                                        12,
                                        True,
                                    )
                                ]
                                if r["recurrence"]
                                else []
                            ),
                        ],
                        spacing=6,
                    ),
                ),
            )
        )
    agenda_body = (
        ft.ListView(controls=agenda, spacing=10, expand=True)
        if events
        else empty(
            app,
            app.t("no_plans"),
            app.w("Добавьте событие на выбранный день", "Add an event for this day"),
            lambda e: open_event_dialog(app, None, app.state.calendar.selected_day),
        )
    )
    agenda_card = panel(
        app,
        fmt_date(app.state.calendar.selected_day),
        ft.Icons.EVENT_NOTE,
        agenda_body,
        [
            icon_button(
                app,
                ft.Icons.ADD,
                app.t("add_event"),
                lambda e: open_event_dialog(app, None, app.state.calendar.selected_day),
            )
        ],
        tone="blue",
    )
    if compact:
        grid_card.expand = False
        grid_card.height = 280 + 40 * len(weeks)
        agenda_card.expand = False
        agenda_card.height = 320
        body = ft.Column(
            [grid_card, agenda_card], expand=True, spacing=12, scroll=ft.ScrollMode.AUTO
        )
    else:
        grid_card.expand = 7
        agenda_card.expand = 4
        body = ft.Row(
            [grid_card, agenda_card],
            expand=True,
            spacing=18,
            vertical_alignment=ft.CrossAxisAlignment.STRETCH,
        )
    return ft.Column([header, modes, chips, body], expand=True, spacing=16)


def build_timeline(app):
    selected = date.fromisoformat(app.state.calendar.selected_day)
    weekly = app.state.calendar.mode == "week"
    start = selected - timedelta(days=selected.weekday()) if weekly else selected
    days = [start + timedelta(days=i) for i in range(7 if weekly else 1)]

    def shift(n):
        app.state.calendar.selected_day = (
            selected + timedelta(days=n * (7 if weekly else 1))
        ).isoformat()
        app.state.calendar.month = date.fromisoformat(app.state.calendar.selected_day).replace(
            day=1
        )
        app._render_body()

    nav = ft.Row(
        [
            icon_button(app, ft.Icons.CHEVRON_LEFT, "Назад", lambda e: shift(-1)),
            label(app, fmt_date(start), 18, bold=True, expand=True),
            icon_button(app, ft.Icons.CHEVRON_RIGHT, "Вперёд", lambda e: shift(1)),
        ]
    )
    columns = []
    scale = 1.25
    for d in days:
        ds = d.isoformat()
        events = app.db.get_events_for_date(ds, app.state.calendar.active_tags or None)
        layers = []
        col_width = 250 if weekly else max(300, (app.page.width or 1200) - 200)
        for minute in range(360, 1440, 30):
            hh = f"{minute // 60:02}:{minute % 60:02}"

            def drop(e, ds=ds, hh=hh):
                source = app.page.get_control(e.src_id)
                if source:
                    r = dict(source.data)
                    r["_source_date"] = r.get("occ_date", r["date"])
                    r["occ_date"] = ds
                    r["time"] = hh
                    open_event_dialog(app, r, ds)

            def add(e, ds=ds, hh=hh):
                app.state.voice.event_time = hh
                open_event_dialog(app, None, ds)

            slot = ft.Container(
                height=30 * scale,
                border=ft.border.only(bottom=ft.BorderSide(0.5, app.C()["border"])),
                on_click=add,
                tooltip=hh + " · добавить событие",
                content=label(app, hh, 10, True),
            )
            layers.append(
                ft.Container(
                    top=(minute - 360) * scale,
                    left=0,
                    right=0,
                    content=ft.DragTarget(group="events", on_accept=drop, content=slot),
                )
            )
        lanes = []
        positioned = []
        for event in events:
            minute = int(event["time"][:2]) * 60 + int(event["time"][3:])
            end = minute + event["duration"]
            if end <= 360:
                continue
            minute = max(360, minute)
            lane = next((i for i, v in enumerate(lanes) if v <= minute), len(lanes))
            if lane == len(lanes):
                lanes.append(end)
            else:
                lanes[lane] = end
            positioned.append((event, minute, lane))
        lane_width = (col_width - 48) / max(1, len(lanes))
        for event, minute, lane in positioned:
            actual_start = int(event["time"][:2]) * 60 + int(event["time"][3:])
            h = max(19, (min(actual_start + event["duration"], 1440) - minute) * scale - 2)
            content = ft.Container(
                height=h,
                padding=5,
                border_radius=8,
                bgcolor=app.C()["accent_soft"],
                border=ft.border.all(1, app.C()["accent_2"]),
                on_click=lambda e, r=event, ds=ds: open_event_dialog(app, r, ds),
                tooltip=event["title"] + " · " + event["time"] + f" · {event['duration']} мин",
                content=label(
                    app,
                    event["time"] + " " + event["title"],
                    11,
                    max_lines=max(1, int(h / 18)),
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            )
            drag = ft.Draggable(
                group="events",
                data=event,
                content=content,
                content_feedback=ft.Container(
                    width=190,
                    padding=12,
                    bgcolor=app.C()["surface"],
                    content=label(app, event["title"]),
                ),
            )
            layers.append(
                ft.Container(
                    left=48 + lane * lane_width,
                    top=(minute - 360) * scale,
                    width=lane_width - 3,
                    height=h,
                    content=drag,
                )
            )
        layers.append(ft.Container(top=1080 * scale, left=0, content=label(app, "24:00", 10, True)))
        early = [
            ev
            for ev in events
            if int(ev["time"][:2]) * 60 + int(ev["time"][3:]) + ev["duration"] <= 360
        ]
        if early:
            nav.controls.append(
                ft.PopupMenuButton(
                    icon=ft.Icons.NIGHTLIGHT_OUTLINED,
                    tooltip="События до 06:00",
                    items=[
                        ft.PopupMenuItem(
                            text=ev["time"] + " " + ev["title"],
                            on_click=lambda e, r=ev: open_event_dialog(app, r, r["occ_date"]),
                        )
                        for ev in early
                    ],
                )
            )
        columns.append(
            ft.Container(
                width=col_width,
                content=ft.Column(
                    [
                        label(app, fmt_date(d), 16, bold=True),
                        ft.Stack(layers, height=1080 * scale + 22, width=col_width),
                    ],
                    spacing=8,
                ),
            )
        )
    timeline = ft.ListView(
        controls=[
            ft.Row(
                columns, scroll=ft.ScrollMode.AUTO, vertical_alignment=ft.CrossAxisAlignment.START
            )
        ],
        expand=True,
    )
    app._timeline = timeline
    nav.controls.insert(
        2,
        ft.TextButton(
            "К 06:00",
            on_click=lambda e: timeline.scroll_to(
                offset=0, duration=0 if app.reduced_motion() else 180
            ),
        ),
    )
    return ft.Column([nav, timeline], expand=True)
