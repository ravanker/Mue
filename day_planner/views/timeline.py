"""30-minute slots with duration-scaled event cards and overlap lanes."""

from datetime import date, timedelta

import flet as ft

from ..constants import fmt_date
from .event_editor import open_event_dialog
from .ui import icon_button, label


def build_timeline(app):
    selected = date.fromisoformat(app.state.calendar.selected_day)
    weekly = app.state.calendar.mode == "week"
    start = selected - timedelta(days=selected.weekday()) if weekly else selected
    days = [start + timedelta(days=i) for i in range(7 if weekly else 1)]

    def shift(n):
        app.state.calendar.selected_day = (
            selected + timedelta(days=n * (7 if weekly else 1))
        ).isoformat()
        app.state.calendar.month = date.fromisoformat(
            app.state.calendar.selected_day
        ).replace(day=1)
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
                app.event_time_draft = hh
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
            h = max(
                19, (min(actual_start + event["duration"], 1440) - minute) * scale - 2
            )
            content = ft.Container(
                height=h,
                padding=5,
                border_radius=8,
                bgcolor=app.C()["accent_soft"],
                border=ft.border.all(1, app.C()["accent_2"]),
                on_click=lambda e, r=event, ds=ds: open_event_dialog(app, r, ds),
                tooltip=event["title"]
                + " · "
                + event["time"]
                + f" · {event['duration']} мин",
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
        layers.append(
            ft.Container(
                top=1080 * scale, left=0, content=label(app, "24:00", 10, True)
            )
        )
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
                            on_click=lambda e, r=ev: open_event_dialog(
                                app, r, r["occ_date"]
                            ),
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
                columns,
                scroll=ft.ScrollMode.AUTO,
                vertical_alignment=ft.CrossAxisAlignment.START,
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
