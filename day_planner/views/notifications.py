"""Reminder notifications and related navigation."""

import json
from datetime import date

import flet as ft


def show_reminder(app, record, text):
    def open_item(e):
        if record["entity"] == "event":
            ds = record["occurrence"]

            ex = app.db.conn.execute(
                """
                SELECT payload
                FROM event_exceptions
                WHERE series_id=? AND original_date=?
                """,
                (record["entity_id"], ds),
            ).fetchone()

            if ex:
                ds = json.loads(ex[0]).get("date", ds)

            app.state.calendar.selected_day = ds
            app.state.calendar.month = date.fromisoformat(ds).replace(day=1)
            app._switch(1)

        elif record["entity"] == "habit":
            app._switch(2)

        else:
            from .task_editor import edit_task

            row = next(
                (r for r in app.db.get_todos() if r["id"] == record["entity_id"]),
                None,
            )

            if row:
                edit_task(app, row=row)

    app.page.open(
        ft.SnackBar(
            content=ft.Text(text),
            action="Открыть",
            on_action=open_item,
        )
    )
