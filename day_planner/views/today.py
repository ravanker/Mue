"""A bounded six-widget dashboard and shared event editor."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import flet as ft

from ..constants import LEGEND, fmt_date, parse_date
from ..dashboard import compose
from .ui import (
    advanced,
    empty,
    field,
    form_body,
    icon_button,
    label,
    primary,
    scroll_items,
    widget,
)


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
        bgcolor=ft.Colors.with_opacity(0.10, tag),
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
                            label(
                                app,
                                when + app.t("cat_" + row["tag"]),
                                11,
                                True,
                                max_lines=1,
                            ),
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


def build_today(app):
    from ..dashboard import restore_menu
    from .live_widgets import currency_widget, weather_widget

    C = app.C()
    today = app.db.today()
    ds = today.isoformat()
    width = (app.page.width or 1440) - (32 if app.is_mobile() else 134)
    height = max(240, (app.page.height or 900) - 180 - (60 if app.is_mobile() else 0))
    columns = 4 if width >= 1440 else 3 if width >= 1020 else 2 if width >= 660 else 1
    app.live_hosts = {}
    head = ft.Row(
        [
            label(
                app,
                app._weekday_full(today) + " " + today.strftime("%d.%m"),
                16,
                bold=True,
                expand=True,
            ),
            *([restore_menu(app)] if app.dashboard_edit else []),
        ],
        height=28,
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
        todos = [
            r
            for r in app.db.get_todos()
            if (
                app.todo_filter == "all"
                or (
                    app.todo_filter == "undated" and not r["due_date"] and not r["done"]
                )
                or (
                    app.todo_filter == "today" and r["due_date"] == ds and not r["done"]
                )
                or (
                    app.todo_filter == "overdue"
                    and r["due_date"]
                    and r["due_date"] < ds
                    and not r["done"]
                )
                or (
                    app.todo_filter in ("open", "done")
                    and bool(r["done"]) == (app.todo_filter == "done")
                )
            )
        ]

        def change(e):
            app.todo_filter = e.control.value
            app._render_body()

        filters = ft.Dropdown(
            value=app.todo_filter,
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
                    ft.Checkbox(
                        value=bool(r["done"]),
                        on_change=toggle,
                        active_color=C["accent"],
                    ),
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

        body = ft.Column(
            [
                filters,
                scroll_items(
                    app,
                    "tasks",
                    todos,
                    row,
                    empty(app, "Задач пока нет", "Добавьте первое дело"),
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
                icon_button(
                    app, ft.Icons.OPEN_IN_NEW, "Все задачи", lambda e: task_list(app)
                ),
                icon_button(
                    app,
                    ft.Icons.ADD,
                    "Добавить задачу",
                    lambda e: _add_todo_dialog(app),
                ),
            ],
            tone="blue",
        )

    def focus():
        sec = app.focus_seconds()
        size = 104
        timer = label(app, f"{sec // 60:02}:{sec % 60:02}", 30, bold=True)
        ring = ft.ProgressRing(
            value=sec / app.focus_duration,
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
                ft.Container(
                    content=timer, width=size, height=size, alignment=ft.Alignment(0, 0)
                ),
            ],
            width=size,
            height=size,
        )
        duration = ft.PopupMenuButton(
            icon=ft.Icons.TUNE,
            tooltip="Длительность",
            items=[
                ft.PopupMenuItem(
                    text=f"{m} минут", on_click=lambda e, m=m: app.focus_reset(m)
                )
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
                            "Пауза" if app.focus_running else "Начать",
                            app.focus_toggle,
                            ft.Icons.PAUSE
                            if app.focus_running
                            else ft.Icons.PLAY_ARROW,
                        ),
                        icon_button(
                            app,
                            ft.Icons.RESTART_ALT,
                            "Сбросить",
                            lambda e: app.focus_reset(),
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
            and (
                h["schedule_kind"] != "quota"
                or app.db.habit_week_count(h["id"]) < h["quota"]
            )
        ]

        def row(h):
            done = app.db.is_habit_done(h["id"], ds)
            return ft.Row(
                [
                    ft.IconButton(
                        ft.Icons.CHECK_CIRCLE
                        if done
                        else ft.Icons.RADIO_BUTTON_UNCHECKED,
                        icon_color=pastel(h["color"]),
                        tooltip="Отметить сегодня",
                        on_click=lambda e: mark_habit(app, h["id"], ds),
                    ),
                    label(app, h["title"], 14, expand=True),
                    label(
                        app, str(app.db.get_habit_streak(h["id"])) + " дн.", 11, True
                    ),
                ],
                spacing=6,
            )

        return widget(
            app,
            ft.Icons.CHECKLIST,
            scroll_items(
                app,
                "habits",
                items,
                row,
                empty(app, "Всё выполнено", "Приятного отдыха"),
            ),
            [
                icon_button(
                    app,
                    ft.Icons.OPEN_IN_NEW,
                    "Открыть привычки",
                    lambda e: app._switch(2),
                )
            ],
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
                    app,
                    ft.Icons.ARROW_FORWARD,
                    "Открыть календарь",
                    lambda e: app._switch(1),
                )
            ],
            tone="blue",
        )

    def free_time():
        busy = []
        for r in app.db.get_events_in_range(
            (today - timedelta(days=1)).isoformat(), ds
        ):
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
                app.event_time_draft = clock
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
        "weather": lambda: weather_widget(app),
        "currency": lambda: currency_widget(app),
        "free_time": free_time,
    }
    grid, count = compose(app, factories, columns, width, height)

    def turn(i):
        app.dashboard_page = i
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
                    icon_color=C["accent_2"]
                    if i == app.dashboard_page
                    else C["border"],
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


from .task_editor import edit_task as _add_todo_dialog
from .task_editor import task_list


def open_event_dialog(app, event_row, date_str):
    C = app.C()
    editing = event_row is not None
    data = dict(event_row) if editing else getattr(app, "voice_event_draft", {})
    app.voice_event_draft = {}
    chosen = (
        parse_date(data.get("occ_date", data.get("date", date_str)))
        or app.db.today().isoformat()
    )
    title = field(
        app,
        app.w("Название события", "Event title"),
        data.get("title", ""),
        autofocus=True,
        max_length=120,
    )
    day = field(
        app,
        app.w("Дата · ДД.ММ.ГГГГ", "Date · DD.MM.YYYY"),
        fmt_date(chosen),
        expand=True,
    )
    clock = field(
        app,
        app.w("Время · ЧЧ:ММ", "Time · HH:MM"),
        data.get("time", getattr(app, "event_time_draft", None) or "09:00"),
        expand=True,
    )
    app.event_time_draft = None
    duration = ft.Dropdown(
        label=app.w("Длительность", "Duration"),
        value=str(data.get("duration", 60)),
        options=[
            ft.dropdown.Option(str(m), app.w(f"{m} мин", f"{m} min"))
            for m in (15, 30, 45, 60, 90, 120, 180, 240)
        ],
        border_radius=12,
        bgcolor=C["surface_2"],
        border_color=C["border"],
        color=C["text"],
        expand=True,
    )
    tag_value = {"value": data.get("tag", "Work")}
    categories = ft.Dropdown(
        label="Раздел",
        value=tag_value["value"],
        options=[ft.dropdown.Option(k, app.t("cat_" + k)) for k in LEGEND],
        on_change=lambda e: tag_value.update(value=e.control.value),
    )
    recurrence = ft.Dropdown(
        label=app.t("repeat"),
        value=data.get("recurrence") or "none",
        options=[
            ft.dropdown.Option(key, app.w(ru, en))
            for key, ru, en in [
                ("none", "Не повторять", "No repeat"),
                ("daily", "Каждый день", "Daily"),
                ("weekly", "Каждую неделю", "Weekly"),
                ("monthly", "Каждый месяц", "Monthly"),
            ]
        ],
        border_radius=12,
        bgcolor=C["surface_2"],
        border_color=C["border"],
        color=C["text"],
    )
    until = field(
        app,
        app.w("Повторять до · необязательно", "Repeat until · optional"),
        fmt_date(data.get("recurrence_end") or ""),
        visible=recurrence.value != "none",
    )

    def rec_change(e):
        until.visible = recurrence.value != "none"
        app.page.update()

    recurrence.on_change = rec_change
    location = field(
        app,
        app.w("Место или ссылка", "Location or link"),
        data.get("location", ""),
        max_length=240,
    )
    details = field(
        app,
        app.w("Описание", "Description"),
        data.get("description", ""),
        multiline=True,
        min_lines=2,
        max_lines=3,
        max_length=1500,
    )
    scope = ft.Dropdown(
        label="Применить изменения",
        value="one",
        visible=bool(data.get("recurrence")),
        options=[
            ft.dropdown.Option("one", "Только этот повтор"),
            ft.dropdown.Option("all", "Вся серия"),
        ],
    )
    reminder = ft.Dropdown(
        label="Напоминание",
        value=str(data.get("reminder_minutes"))
        if data.get("reminder_minutes") is not None
        else "",
        options=[ft.dropdown.Option("", "Нет")]
        + [ft.dropdown.Option(str(m), f"За {m} мин") for m in (0, 5, 15, 30, 60, 1440)],
    )
    conflict_ack = ft.Checkbox(
        label="Сохранить несмотря на пересечение", value=False, visible=False
    )
    err = label(app, "", 12)
    err.color = C["danger"]

    def set_day(value):
        day.value = fmt_date(value)
        day.error_text = None
        app.page.update()

    def pick_date(e):
        value = datetime.fromisoformat(
            parse_date(day.value or "") or app.db.today().isoformat()
        )
        picker = ft.DatePicker(
            value=value,
            first_date=datetime(2000, 1, 1),
            last_date=datetime(2100, 12, 31),
            on_change=lambda e: set_day(e.control.value.date()),
        )
        app.page.open(picker)

    day.suffix = icon_button(
        app, ft.Icons.CALENDAR_MONTH, app.w("Выбрать дату", "Pick date"), pick_date
    )

    def pick_time(e):
        def change(ev):
            clock.value = ev.control.value.strftime("%H:%M")
            clock.error_text = None
            app.page.update()

        try:
            value = datetime.strptime(clock.value or "", "%H:%M").time()
        except ValueError:
            value = datetime.strptime("09:00", "%H:%M").time()
        app.page.open(
            ft.TimePicker(
                value=value,
                on_change=change,
                help_text=app.w("Выберите время", "Pick time"),
                cancel_text=app.t("cancel"),
                confirm_text=app.t("save"),
            )
        )

    clock.suffix = icon_button(
        app, ft.Icons.ACCESS_TIME, app.w("Выбрать время", "Pick time"), pick_time
    )

    def save(e):
        d = parse_date(day.value or "")
        name = (title.value or "").strip()
        try:
            parsed = datetime.strptime((clock.value or "").strip(), "%H:%M").strftime(
                "%H:%M"
            )
        except ValueError:
            parsed = None
        title.error_text = None if name else app.w("Введите название", "Enter a title")
        day.error_text = None if d else app.w("Проверьте дату", "Check date")
        clock.error_text = (
            None if parsed else app.w("Формат времени: 09:30", "Use HH:MM, e.g. 09:30")
        )
        rec = None if recurrence.value == "none" else recurrence.value
        end = (
            parse_date(until.value or "")
            if rec and (until.value or "").strip()
            else None
        )
        until.error_text = None
        if rec and (until.value or "").strip() and (not end or (d and end < d)):
            until.error_text = app.w(
                "Дата окончания не раньше начала", "End date must not precede start"
            )
        if (
            d is None
            or not name
            or parsed is None
            or until.error_text
        ):
            err.value = app.w("Исправьте отмеченные поля", "Fix the highlighted fields")
            if until.error_text:
                extra.controls[1].visible = True
            app.page.update()
            return
        kwargs = {
            "duration": int(duration.value or 60),
            "location": (location.value or "").strip(),
            "description": (details.value or "").strip(),
        }
        conflicts = app.db.conflicts(
            d,
            parsed,
            int(duration.value or 60),
            (data["id"], data.get("original_date", data.get("date")))
            if editing
            else None,
        )
        if conflicts and not conflict_ack.value:
            conflict_ack.visible = True
            err.value = "Пересечение: " + ", ".join(x["title"] for x in conflicts)
            app.page.update()
            return
        reminder_value = int(reminder.value) if reminder.value else None
        if editing and data.get("recurrence") and scope.value == "one":
            app.db.set_exception(
                data["id"],
                data.get("original_date", data["date"]),
                dict(
                    date=d,
                    time=parsed,
                    title=name,
                    tag=tag_value["value"],
                    reminder_minutes=reminder_value,
                    **kwargs,
                ),
            )
        else:
            if editing:
                base = app.db.conn.execute(
                    "SELECT date FROM events WHERE id=?", (data["id"],)
                ).fetchone()[0]
                # When editing a later occurrence, keep series start unless the date was changed.
                series_date = (
                    (
                        date.fromisoformat(base)
                        + (
                            date.fromisoformat(d)
                            - date.fromisoformat(
                                data.get(
                                    "_source_date", data.get("occ_date", data["date"])
                                )
                            )
                        )
                    ).isoformat()
                    if data.get("recurrence")
                    else d
                )
                app.db.update_event(
                    data["id"],
                    series_date,
                    parsed,
                    name,
                    tag_value["value"],
                    rec,
                    end,
                    **kwargs,
                )
                eid = data["id"]
            else:
                eid = app.db.add_event(
                    d, parsed, name, tag_value["value"], rec, end, **kwargs
                )
            with app.db.conn:
                app.db.conn.execute(
                    "UPDATE events SET reminder_minutes=? WHERE id=?",
                    (reminder_value, eid),
                )
        app.selected_day = d
        app.cal_month = date.fromisoformat(d).replace(day=1)
        app._close_dialog(dialog)
        app._render_body()
        app.toast(
            "Событие сохранено",
            "Отменить" if editing else None,
            (lambda e: app.undo()) if editing else None,
        )

    def remove(e):
        app._close_dialog(dialog)
        if data.get("recurrence") and scope.value == "one":
            app.confirm_delete(
                "Пропустить этот повтор?",
                lambda: app.db.set_exception(
                    data["id"], data.get("original_date", data["date"]), cancelled=True
                ),
            )
        else:
            app.confirm_delete(
                "Удалить всю серию?" if data.get("recurrence") else "Удалить событие?",
                lambda: app.db.delete_event(data["id"]),
            )

    day.expand = False
    extra = advanced(
        app,
        [recurrence, until, reminder, location, details],
        "Повтор, напоминание и детали",
    )

    def change_scope(e):
        recurrence.disabled = bool(data.get("recurrence")) and scope.value == "one"
        until.disabled = recurrence.disabled
        app.page.update()

    recurrence.disabled = bool(data.get("recurrence"))
    until.disabled = recurrence.disabled
    scope.on_change = change_scope
    content = form_body(
        app,
        [
            title,
            *([scope] if data.get("recurrence") else []),
            day,
            ft.Row([clock, duration], spacing=12),
            categories,
            extra,
            conflict_ack,
            err,
        ],
        height=440,
    )
    dialog = ft.AlertDialog(
        modal=True,
        title=label(
            app, "Изменить событие" if editing else "Новое событие", 22, bold=True
        ),
        content=content,
        actions=[
            *(
                [icon_button(app, ft.Icons.DELETE_OUTLINE, app.t("delete"), remove)]
                if editing
                else []
            ),
            ft.TextButton(
                app.t("cancel"), on_click=lambda e: app._close_dialog(dialog)
            ),
            primary(app, app.t("save"), save, ft.Icons.CHECK),
        ],
    )
    app.open_dialog(dialog)
