"""Event creation and editing dialogs."""

from datetime import date, datetime

import flet as ft

from ..constants import LEGEND, fmt_date, parse_date
from .ui import (
    advanced,
    field,
    form_body,
    icon_button,
    label,
    primary,
)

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
