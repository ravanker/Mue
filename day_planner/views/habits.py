"""Interactive monthly habit matrix with explicit width and height."""

import calendar
import json
import math
from datetime import date, datetime

import flet as ft

from ..constants import HABIT_COLORS, fmt_date, parse_date
from .ui import advanced, empty, field, form_body, icon_button, label, panel, primary


def pastel(color):
    old = [
        "#9254F4",
        "#5B8CFF",
        "#D76CBF",
        "#B27B29",
        "#258664",
        "#C45174",
        "#7659B5",
        "#5680A3",
    ]
    return HABIT_COLORS[old.index(color.upper())] if color.upper() in old else color


def build_habits(app):
    C = app.C()
    first = app.state.habits.month
    today = app.db.today()
    days = calendar.monthrange(first.year, first.month)[1]
    habits = app.db.get_habits()
    logs = app.db.get_habit_logs_for_range(
        first.isoformat(), date(first.year, first.month, days).isoformat()
    )

    def shift(delta):
        m = first.month - 1 + delta
        app.state.habits.month = date(first.year + m // 12, m % 12 + 1, 1)
        app._render_body()

    def go_today(e):
        app.state.habits.month = today.replace(day=1)
        app._render_body()

    header = ft.Row(
        [
            label(app, app.t("habits"), 26, bold=True, expand=True),
            primary(app, app.t("new_habit"), lambda e: _habit_dialog(app)),
        ]
    )
    nav = ft.Row(
        [
            icon_button(
                app,
                ft.Icons.CHEVRON_LEFT,
                app.w("Предыдущий месяц", "Previous month"),
                lambda e: shift(-1),
            ),
            label(app, f"{app._month_name(first.month)} {first.year}", 18, bold=True),
            icon_button(
                app,
                ft.Icons.CHEVRON_RIGHT,
                app.w("Следующий месяц", "Next month"),
                lambda e: shift(1),
            ),
            ft.TextButton(app.t("today"), on_click=go_today),
        ],
        wrap=True,
    )
    # Width is explicit before either scroll view: Flutter never lays out an
    # expanded child with unbounded horizontal constraints.
    name_w = 190
    cell_w = 28
    gap = 4
    table_width = name_w + (cell_w + gap) * days + 90
    headers = [
        ft.Container(
            width=name_w, content=label(app, app.w("Привычка", "Habit"), 13, True)
        )
    ]
    for d in range(1, days + 1):
        headers.append(
            ft.Container(
                width=cell_w,
                content=label(app, str(d), 12, True, text_align=ft.TextAlign.CENTER),
            )
        )
    headers.append(
        ft.Container(width=74, content=label(app, app.w("Итого", "Total"), 12, True))
    )
    rows = [ft.Row(headers, spacing=gap, height=32)]
    for h in habits:
        cells = [
            ft.Container(
                width=name_w,
                content=ft.TextButton(
                    content=label(app, h["title"], 14, max_lines=2),
                    tooltip=app.w("Изменить привычку", "Edit habit"),
                    on_click=lambda e, h=h: _habit_dialog(app, row=h),
                    style=ft.ButtonStyle(padding=0),
                ),
            )
        ]
        count = 0
        for d in range(1, days + 1):
            current = date(first.year, first.month, d)
            ds = current.isoformat()
            done = (h["id"], ds) in logs
            if done:
                count += 1
            log = app.db.conn.execute(
                "SELECT value,target_snapshot FROM habit_logs WHERE habit_id=? AND date=?",
                (h["id"], ds),
            ).fetchone()
            value = log[0] if log else 0
            target = log[1] if log else app.db.habit_config(h["id"], ds)["target"]
            scheduled = app.db.habit_due(h["id"], ds)

            def toggle(e, hid=h["id"], value=ds):
                mark_habit(app, hid, value)

            cells.append(
                ft.Container(
                    width=cell_w,
                    height=28,
                    border_radius=14,
                    bgcolor=pastel(h["color"])
                    if done
                    else C["accent_soft"]
                    if value > 0
                    else C["surface_2"],
                    border=ft.border.all(
                        1, C["accent_2"] if current == today else C["border"]
                    ),
                    content=ft.Icon(ft.Icons.CHECK, size=17, color="#334757")
                    if done
                    else label(
                        app,
                        "◐" if value > 0 else "—" if not scheduled else "",
                        11,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    alignment=ft.Alignment(0, 0),
                    opacity=0.45
                    if current > today or not app.db.habit_due(h["id"], ds)
                    else 1,
                    tooltip=h["title"]
                    + " · "
                    + fmt_date(current)
                    + f" · {value:g}/{target:g} "
                    + ("пауза / отдых" if not scheduled else ""),
                    on_click=toggle
                    if current == today and app.db.habit_due(h["id"], ds)
                    else None,
                )
            )
        cells.append(
            ft.Container(
                width=74,
                content=label(
                    app,
                    str(count) + app.w(" дн.", " d"),
                    13,
                    True,
                    text_align=ft.TextAlign.CENTER,
                ),
            )
        )
        rows.append(ft.Row(cells, spacing=gap, height=52))
    if habits:
        table = ft.Container(
            width=table_width,
            height=40 + 60 * len(habits),
            content=ft.Column(rows, spacing=8),
        )
        horizontal = ft.Row(
            [table],
            scroll=ft.ScrollMode.AUTO,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )
        body = ft.ListView(controls=[horizontal], expand=True)
    else:
        body = empty(
            app,
            app.t("no_habits"),
            app.w(
                "Добавьте привычку и отмечайте дни", "Add a habit and check off days"
            ),
            lambda e: _habit_dialog(app),
        )
    return ft.Column(
        [header, nav, panel(app, None, None, body, tone="teal")],
        spacing=14,
        expand=True,
    )


def _habit_dialog(app, e=None, row=None):
    C = app.C()
    title = field(
        app, app.t("name"), row["title"] if row else "", autofocus=True, max_length=80
    )
    chosen = {"color": pastel(row["color"]) if row else HABIT_COLORS[0]}
    swatches = ft.Row(wrap=True, spacing=8)

    def draw():
        swatches.controls = []
        for color in HABIT_COLORS:

            def pick(e, c=color):
                chosen["color"] = c
                draw()
                app.page.update()

            swatches.controls.append(
                ft.Container(
                    width=34,
                    height=34,
                    border_radius=17,
                    bgcolor=color,
                    border=ft.border.all(
                        3, C["text"] if chosen["color"] == color else color
                    ),
                    on_click=pick,
                )
            )

    draw()
    data = dict(row or {})
    kind = ft.Dropdown(
        label="Режим",
        value=data.get("schedule_kind", "daily"),
        options=[
            ft.dropdown.Option(k, v)
            for k, v in [
                ("daily", "Каждый день"),
                ("weekdays", "По дням недели"),
                ("quota", "Несколько раз в неделю"),
            ]
        ],
    )
    weekdays = [
        ft.Checkbox(
            width=64,
            label=n,
            value=i in json.loads(data.get("weekdays", "[0,1,2,3,4,5,6]")),
        )
        for i, n in enumerate(["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"])
    ]
    quota = field(app, "Дней в неделю · 1–7", str(data.get("quota", 3)))
    target = field(app, "Цель за день", str(data.get("target", 1)))
    unit = field(app, "Единица · минут, страниц, стаканов", data.get("unit", ""))
    reminder = field(
        app, "Напоминать в · ЧЧ:ММ (необязательно)", data.get("reminder_time") or ""
    )
    pause = field(
        app, "Пауза до · ДД.ММ.ГГГГ", fmt_date(data.get("paused_until") or "")
    )
    weekday_row = ft.Row(
        weekdays, wrap=True, spacing=0, visible=kind.value == "weekdays"
    )
    quota.visible = kind.value == "quota"

    def change_kind(e):
        weekday_row.visible = kind.value == "weekdays"
        quota.visible = kind.value == "quota"
        app.page.update()

    kind.on_change = change_kind
    error = label(app, "", 12)

    def save(e):
        try:
            if reminder.value:
                datetime.strptime(reminder.value, "%H:%M")
            q = int(quota.value or "")
            t = float((target.value or "").replace(",", "."))
            ds = parse_date(pause.value) if pause.value else None
            if not 1 <= q <= 7 or t <= 0 or not math.isfinite(t):
                raise ValueError("Проверьте цель и число дней")
            if pause.value and not ds:
                raise ValueError("Проверьте дату паузы")
            days = [i for i, c in enumerate(weekdays) if c.value]
            if kind.value == "weekdays" and not days:
                raise ValueError("Выберите дни недели")
        except ValueError as ex:
            error.value = str(ex)
            app.page.update()
            return
        text = (title.value or "").strip()
        if not text:
            title.error_text = app.w("Введите название", "Enter a name")
            app.page.update()
            return
        if row:
            app.db.update_habit(row["id"], text, chosen["color"])
            hid = row["id"]
        else:
            hid = app.db.add_habit(text, chosen["color"])
        app.db.configure_habit(
            hid,
            schedule_kind=kind.value,
            weekdays=json.dumps(days),
            quota=q,
            target=t,
            unit=unit.value,
            paused_until=ds,
            reminder_time=reminder.value or None,
        )
        app._close_dialog(dialog)
        app._render_body()

    def remove(e):
        if row is None:
            return

        habit_id = row["id"]

        app._close_dialog(dialog)

        app.confirm_delete(
            app.w(
                "Удалить привычку и историю?",
                "Delete habit and history?",
            ),
            lambda: app.db.delete_habit(habit_id),
        )

    dialog = ft.AlertDialog(
        modal=True,
        title=label(
            app,
            app.w("Изменить привычку", "Edit habit") if row else app.t("new_habit"),
            22,
            bold=True,
        ),
        content=form_body(
            app,
            [
                title,
                swatches,
                kind,
                weekday_row,
                quota,
                advanced(app, [target, unit, reminder, pause], "Цель и напоминания"),
                error,
            ],
            height=420,
        ),
        bgcolor=C["surface"],
        shape=ft.RoundedRectangleBorder(radius=24),
        actions=[
            *(
                [icon_button(app, ft.Icons.DELETE_OUTLINE, app.t("delete"), remove)]
                if row
                else []
            ),
            ft.TextButton(
                app.t("cancel"), on_click=lambda e: app._close_dialog(dialog)
            ),
            primary(app, app.t("save"), save, ft.Icons.CHECK),
        ],
    )
    app.open_dialog(dialog)


def mark_habit(app, hid, ds):
    if ds != app.db.today().isoformat():
        app.toast("Можно изменять отметки только за сегодня")
        return
    h = app.db.habit_config(hid, ds)
    if h["target"] == 1 and not h["unit"]:
        app.db.toggle_habit(hid, ds)
        app._render_body()
        return
    old = app.db.conn.execute(
        "SELECT value FROM habit_logs WHERE habit_id=? AND date=?", (hid, ds)
    ).fetchone()
    value = field(
        app,
        f"Количество · {h['unit']} (цель {h['target']:g})",
        str(old[0] if old else 0),
        autofocus=True,
    )

    def save(e):
        try:
            n = float((value.value or "").replace(",", "."))
            if n < 0:
                raise ValueError("Введите неотрицательное число")
            app.db.set_habit_value(hid, ds, n)
        except ValueError as ex:
            value.error_text = str(ex)
            app.page.update()
            return
        app._close_dialog(dialog)
        app._render_body()

    dialog = ft.AlertDialog(
        title=label(app, h["title"], 20, bold=True),
        content=value,
        actions=[
            ft.TextButton("Отмена", on_click=lambda e: app._close_dialog(dialog)),
            primary(app, "Сохранить", save),
        ],
    )
    app.open_dialog(dialog)
