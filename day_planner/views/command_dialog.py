
"""Command result presentation and confirmation."""

import flet as ft

from ..services.commands import CommandResult
from .event_editor import open_event_dialog
from .ui import label, primary


def present_command(
    app,
    result: CommandResult,
) -> str:

    if result.tab is not None:
        app._switch(result.tab)

    if result.open_event:
        if result.event_draft is not None:
            app.voice_event_draft = result.event_draft
            app.event_time_draft = (
                result.event_draft.get("time")
            )

        open_event_dialog(
            app,
            result.event_row,
            result.event_day,
        )

    if (
        result.confirmation is not None
        and result.action is not None
    ):
        confirm_command(app, result)

    return result.message


def confirm_command(
    app,
    result: CommandResult,
):
    action = result.action

    if action is None:
        return

    used = False

    def confirm(e):
        nonlocal used

        if used:
            return

        used = True

        try:
            action()

        except ValueError as ex:
            used = False
            app.toast(str(ex))
            return

        app._close_dialog(dialog)
        app._render_body()
        app.toast("Готово")

    dialog = ft.AlertDialog(
        title=label(
            app,
            "Mue · подтверждение",
            22,
            bold=True,
        ),
        content=label(
            app,
            result.confirmation or "",
        ),
        actions=[
            ft.TextButton(
                "Отмена",
                on_click=lambda e: (
                    app._close_dialog(dialog)
                ),
            ),
            primary(
                app,
                "Подтвердить",
                confirm,
            ),
        ],
    )

    app.open_dialog(dialog)
