"""Application dialogs and notifications."""

import flet as ft

from .ui import label


class DialogManager:
    def __init__(self, app):
        self.app = app
        self.dialogs: list[ft.AlertDialog] = []

    def open(self, dialog):
        app = self.app

        dialog.bgcolor = app.C()["surface"]
        dialog.modal = True
        dialog.shape = ft.RoundedRectangleBorder(radius=24)

        def style(control):
            if isinstance(control, ft.Dropdown):
                control.bgcolor = app.C()["surface_2"]
                control.border_color = app.C()["border"]
                control.border_radius = 12
                control.color = app.C()["text"]

            for child in control._get_children():
                style(child)

        style(dialog)

        self.dialogs.append(dialog)
        app.page.open(dialog)

    def close(self, dialog):
        self.app.state.navigation.editing_text = False

        if dialog in self.dialogs:
            self.dialogs.remove(dialog)

        self.app.page.close(dialog)

    def toast(self, text, action=None, on_action=None):
        app = self.app

        app.page.open(
            ft.SnackBar(
                content=label(app, text, 14),
                bgcolor=app.C()["elevated"],
                behavior=ft.SnackBarBehavior.FLOATING,
                shape=ft.RoundedRectangleBorder(radius=16),
                action=action,
                action_color=app.C()["accent_2"],
                on_action=on_action,
                margin=ft.margin.all(16),
                elevation=5,
            )
        )

    def confirm_delete(self, title, action):
        app = self.app

        def remove(e):
            self.close(dialog)
            action()
            app._render_body()

            if app.db.undo_stack:
                self.toast(
                    "Удалено",
                    "Отменить",
                    lambda e: app.undo(),
                )

        dialog = ft.AlertDialog(
            modal=True,
            title=label(app, title, 20, bold=True),
            content=label(
                app,
                app.w(
                    "Удалить выбранную запись? Удаление записи можно отменить через Ctrl+Z.",
                    "Delete the selected record? Use Ctrl+Z to undo record deletion.",
                ),
            ),
            bgcolor=app.C()["surface"],
            shape=ft.RoundedRectangleBorder(radius=24),
            actions=[
                ft.TextButton(
                    app.t("cancel"),
                    on_click=lambda e: self.close(dialog),
                ),
                ft.TextButton(
                    app.t("delete"),
                    style=ft.ButtonStyle(color=app.C()["danger"]),
                    on_click=remove,
                ),
            ],
        )

        self.open(dialog)
