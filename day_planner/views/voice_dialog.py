
"""Mue voice and text command dialog."""

import flet as ft

from .ui import field, label, primary


def open_voice_dialog(app):
    command = field(
        app,
        "Команда для Mue",
        "",
        autofocus=True,
        multiline=True,
        min_lines=2,
        max_lines=4,
    )

    feedback = label(
        app,
        "Например: добавь событие тренировка завтра в 18:30",
        12,
        True,
    )

    def submit(e):
        text = (command.value or "").strip()

        if not text:
            command.error_text = (
                "Введите или произнесите команду"
            )
            app.page.update()
            return

        app._close_dialog(dialog)

        app._show_voice_feedback(
            app.mue.process(text)
        )

    def listen(e):
        feedback.value = "Слушаю…"
        app.page.update()

        def result(text):
            async def apply():
                command.value = text
                feedback.value = (
                    "Проверьте распознанный текст"
                )
                app.page.update()

            app.page.run_task(apply)

        def error(text):
            async def apply():
                feedback.value = text
                app.page.update()

            app.page.run_task(apply)

        app.mue.listen_once(result, error)

    dialog = ft.AlertDialog(
        title=label(
            app,
            "Mue · помощник",
            22,
            bold=True,
        ),
        content=ft.Container(
            width=440,
            content=ft.Column(
                [command, feedback],
                tight=True,
            ),
        ),
        actions=[
            ft.TextButton(
                "Закрыть",
                on_click=lambda e: (
                    app._close_dialog(dialog)
                ),
            ),
            ft.TextButton(
                "Говорить",
                icon=ft.Icons.MIC,
                on_click=listen,
            ),
            primary(
                app,
                "Разобрать команду",
                submit,
            ),
        ],
    )

    app.open_dialog(dialog)
