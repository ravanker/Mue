from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import flet as ft

from ..constants import LEGEND, fmt_date, parse_date
from .ui import advanced, field, form_body, icon_button, label, primary


def edit_task(app, e=None, row=None):
    r = dict(row or {})
    title = field(app, "Задача", r.get("text", ""), autofocus=True)
    due = field(app, "Срок · ДД.ММ.ГГГГ", fmt_date(r.get("due_date") or ""))
    clock = field(app, "Напомнить в · ЧЧ:ММ (необязательно)", "")
    if r.get("due_at"):
        clock.value = (
            datetime.fromisoformat(r["due_at"])
            .astimezone(ZoneInfo(app.db.get_setting("timezone", "Asia/Vladivostok")))
            .strftime("%H:%M")
        )
    priority = ft.Dropdown(
        label="Приоритет",
        value=str(r.get("priority", 0)),
        options=[
            ft.dropdown.Option(str(i), v)
            for i, v in enumerate(["Обычный", "Важный", "Срочный"])
        ],
    )
    category = ft.Dropdown(
        label="Категория",
        value=r.get("category") or "Personal",
        options=[ft.dropdown.Option(k, app.t("cat_" + k)) for k in LEGEND],
    )
    repeat = ft.Dropdown(
        label="Повтор · настройки серии",
        value=r.get("repeat") or "",
        options=[
            ft.dropdown.Option(k, v)
            for k, v in [
                ("", "Нет"),
                ("daily", "Ежедневно"),
                ("weekdays", "По будням"),
                ("weekly", "Еженедельно"),
                ("monthly", "Ежемесячно"),
            ]
        ],
    )
    parent = ft.Dropdown(
        label="Родительская задача",
        value=str(r.get("parent_id") or ""),
        options=[ft.dropdown.Option("", "Самостоятельная задача")]
        + [
            ft.dropdown.Option(str(t["id"]), t["text"])
            for t in app.db.get_todos()
            if t["id"] != r.get("id") and not t["parent_id"]
        ],
    )
    err = label(app, "", 12)

    def save(e):
        ds = parse_date(due.value or "") if due.value else None
        try:
            task_title = (title.value or "").strip()
            if not task_title:
                raise ValueError("Введите название")
            if due.value and not ds:
                raise ValueError("Проверьте дату")
            if repeat.value and not ds:
                raise ValueError("Для повторения нужен срок")
            at = None
            if clock.value:
                if not ds:
                    raise ValueError("Для напоминания нужна дата")
                t = datetime.strptime(clock.value, "%H:%M").time()
                at = (
                    datetime.combine(
                        datetime.fromisoformat(ds).date(),
                        t,
                        ZoneInfo(app.db.get_setting("timezone", "Asia/Vladivostok")),
                    )
                    .astimezone(timezone.utc)
                    .isoformat()
                )
            kwargs = {
                "due_date": ds,
                "due_at": at,
                "priority": int(priority.value or "0"),
                "category": category.value,
                "repeat": repeat.value,
                "parent_id": int(parent.value) if parent.value else None,
            }
            if row:
                app.db.update_todo(r["id"], task_title, **kwargs)
            else:
                app.db.add_todo(task_title, **kwargs)
        except ValueError as ex:
            err.value = str(ex)
            app.page.update()
            return
        app._close_dialog(dialog)
        app._render_body()

    def remove(e):
        app._close_dialog(dialog)
        app.confirm_delete(
            "Удалить задачу и подзадачи?", lambda: app.db.delete_todo(r["id"])
        )

    dialog = ft.AlertDialog(
        title=label(app, "Изменить задачу" if row else "Новая задача", 22, bold=True),
        content=form_body(
            app,
            [
                title,
                due,
                priority,
                advanced(
                    app,
                    [clock, category, repeat, parent],
                    "Напоминание, раздел и повтор",
                ),
                err,
            ],
            height=380,
        ),
        actions=[
            *(
                [icon_button(app, ft.Icons.DELETE_OUTLINE, "Удалить", remove)]
                if row
                else []
            ),
            ft.TextButton("Отмена", on_click=lambda e: app._close_dialog(dialog)),
            primary(app, "Сохранить", save),
        ],
    )
    app.open_dialog(dialog)


def task_list(app):
    body = ft.ListView(expand=True, spacing=6)
    chosen = {"value": "open"}

    def draw():
        today = app.db.today().isoformat()
        body.controls = []
        for r in app.db.get_todos():
            key = chosen["value"]
            if key == "open" and r["done"] or key == "done" and not r["done"]:
                continue
            if key == "today" and (r["done"] or r["due_date"] != today):
                continue
            if key == "overdue" and (
                r["done"] or not r["due_date"] or r["due_date"] >= today
            ):
                continue
            if key == "undated" and (r["done"] or r["due_date"]):
                continue

            def toggle(e, r=r):
                app.db.toggle_todo(r["id"], e.control.value)
                draw()
                app.page.update()
                app._render_body()

            def edit(e, r=r):
                app._close_dialog(dialog)
                edit_task(app, row=r)

            body.controls.append(
                ft.Row(
                    [
                        ft.Checkbox(value=bool(r["done"]), on_change=toggle),
                        ft.TextButton(
                            content=label(
                                app,
                                ("↳ " if r["parent_id"] else "") + r["text"],
                                14,
                                expand=True,
                            ),
                            expand=True,
                            on_click=edit,
                        ),
                        label(
                            app,
                            fmt_date(r["due_date"]) if r["due_date"] else "Без срока",
                            12,
                            True,
                        ),
                    ]
                )
            )

    def change(e):
        chosen["value"] = e.control.value
        draw()
        app.page.update()

    filters = ft.Dropdown(
        value="open",
        options=[
            ft.dropdown.Option(k, v)
            for k, v in [
                ("open", "В работе"),
                ("today", "Сегодня"),
                ("overdue", "Просрочено"),
                ("undated", "Без срока"),
                ("done", "Готово"),
                ("all", "Все"),
            ]
        ],
        on_change=change,
    )
    draw()
    dialog = ft.AlertDialog(
        title=label(app, "Все задачи", 22, bold=True),
        content=ft.Container(
            width=620, height=450, content=ft.Column([filters, body], expand=True)
        ),
        actions=[
            ft.TextButton("Закрыть", on_click=lambda e: app._close_dialog(dialog)),
            primary(
                app, "Добавить", lambda e: (app._close_dialog(dialog), edit_task(app))
            ),
        ],
    )
    app.open_dialog(dialog)
