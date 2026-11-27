"""Application shell and navigation interface."""

import flet as ft

from ..theme import (
    accent_gradient,
    card_gradient,
    glow_shadow,
    soft_bg_gradient,
)
from .ui import icon_button, label


class AppShell:
    def __init__(self, app):
        self.app = app

    def build(self):
        app = self.app
        mobile = app.is_mobile()

        content = ft.Column(
            [
                self.toolbar(),
                ft.Container(
                    content=app._content_host,
                    expand=True,
                    padding=ft.padding.only(
                        left=16 if mobile else 106,
                        right=16 if mobile else 28,
                        bottom=16,
                        top=8,
                    ),
                ),
                *([self.bottom_nav()] if mobile else []),
            ],
            expand=True,
            spacing=0,
        )

        children = [
            ft.Container(
                content=content,
                left=0,
                right=0,
                top=0,
                bottom=0,
            )
        ]

        if not mobile:
            rail = self.sidebar()
            rail.left = 20
            rail.top = 124
            children.append(rail)

        return ft.Container(
            expand=True,
            gradient=soft_bg_gradient(app.dark) if app.neon() > 0 else None,
            bgcolor=app.C()["bg"],
            content=ft.Stack(
                children,
                expand=True,
                clip_behavior=ft.ClipBehavior.NONE,
            ),
        )

    def toolbar(self):
        app = self.app
        C = app.C()

        app._voice_status = ft.Text(
            app._voice_text,
            size=12,
            color=C["text_sec"],
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )

        group = ft.Container(
            padding=4,
            border_radius=18,
            gradient=card_gradient(app.dark),
            border=ft.border.all(1, C["border"]),
            content=ft.Row(
                [
                    icon_button(
                        app,
                        ft.Icons.CHECK
                        if app.state.dashboard.editing
                        else ft.Icons.EDIT_OUTLINED,
                        "Завершить редактирование"
                        if app.state.dashboard.editing
                        else "Редактировать главный экран",
                        app.toggle_dashboard_edit,
                        app.state.dashboard.editing,
                    ),
                    icon_button(
                        app,
                        ft.Icons.PERSON_OUTLINE,
                        app.w("Личный кабинет", "Profile"),
                        lambda e: app._switch(4),
                        app.state.navigation.tab == 4,
                    ),
                    icon_button(
                        app,
                        ft.Icons.MIC_NONE,
                        app.w(
                            "Mue · голосовой помощник",
                            "Mue · voice assistant",
                        ),
                        app._on_mic_click,
                    ),
                    icon_button(
                        app,
                        ft.Icons.LIGHT_MODE_OUTLINED
                        if app.dark
                        else ft.Icons.DARK_MODE_OUTLINED,
                        app.w("Переключить тему", "Switch theme"),
                        app._toggle_theme,
                    ),
                ],
                spacing=2,
                tight=True,
            ),
        )

        return ft.Container(
            height=76,
            padding=ft.padding.symmetric(horizontal=20 if app.is_mobile() else 28),
            content=ft.Row(
                [
                    ft.Icon(
                        ft.Icons.AUTO_AWESOME,
                        color=C["accent_2"],
                        size=26,
                    ),
                    label(app, "Mue", 24, bold=True),
                    ft.Container(expand=True),
                    *(
                        []
                        if app.is_mobile()
                        else [
                            ft.Container(
                                content=app._voice_status,
                                width=280,
                            )
                        ]
                    ),
                    group,
                ],
                spacing=10,
            ),
        )

    def sidebar(self):
        app = self.app
        C = app.C()

        labels = []

        items = [
            (ft.Icons.SPACE_DASHBOARD_OUTLINED, app.t("today"), 0),
            (ft.Icons.CALENDAR_MONTH_OUTLINED, app.t("calendar"), 1),
            (ft.Icons.CHECKLIST_ROUNDED, app.t("habits"), 2),
            (ft.Icons.STICKY_NOTE_2_OUTLINED, app.t("notes"), 3),
        ]

        rows = []

        for icon, title, idx in items:
            active = app.state.navigation.tab == idx

            caption = label(
                app,
                title,
                14,
                bold=active,
                visible=app.state.navigation.sidebar_open,
                expand=True,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            )

            labels.append(caption)

            rows.append(
                ft.Container(
                    height=48,
                    border_radius=14,
                    gradient=accent_gradient(app.dark) if active else None,
                    content=ft.TextButton(
                        content=ft.Row(
                            [
                                ft.Icon(
                                    icon,
                                    size=22,
                                    color="#FFFFFF" if active else C["text_sec"],
                                ),
                                caption,
                            ],
                            spacing=14,
                        ),
                        tooltip=title,
                        on_click=lambda e, i=idx: app._switch(i),
                        style=ft.ButtonStyle(
                            padding=12,
                            shape=ft.RoundedRectangleBorder(radius=14),
                        ),
                    ),
                )
            )

        rail = ft.Container(
            width=198 if app.state.navigation.sidebar_open else 72,
            height=252,
            padding=10,
            border_radius=24,
            gradient=card_gradient(app.dark),
            border=ft.border.all(1, C["border"]),
            shadow=glow_shadow("#A557F5", 28, 0.22 * app.neon()),
            animate=None
            if app.reduced_motion()
            else ft.Animation(180, ft.AnimationCurve.EASE_OUT),
            content=ft.Column(rows, spacing=10, tight=True),
        )

        def hover(e):
            app.state.navigation.sidebar_open = e.data == "true"
            rail.width = 198 if app.state.navigation.sidebar_open else 72

            for x in labels:
                x.visible = app.state.navigation.sidebar_open

            rail.update()

        rail.on_hover = hover

        def focus(e):
            app.state.navigation.sidebar_open = True
            rail.width = 198

            for x in labels:
                x.visible = True

            rail.update()

        for row in rows:
            if isinstance(row.content, ft.TextButton):
                row.content.on_focus = focus

        return rail

    def bottom_nav(self):
        app = self.app

        return ft.Container(
            height=60,
            padding=6,
            bgcolor=app.C()["nav"],
            content=ft.Row(
                [
                    icon_button(
                        app,
                        icon,
                        app.t(key),
                        lambda e, i=i: app._switch(i),
                        i == app.state.navigation.tab,
                    )
                    for i, (icon, key) in enumerate(
                        [
                            (ft.Icons.SPACE_DASHBOARD_OUTLINED, "today"),
                            (ft.Icons.CALENDAR_MONTH_OUTLINED, "calendar"),
                            (ft.Icons.CHECKLIST, "habits"),
                            (ft.Icons.STICKY_NOTE_2_OUTLINED, "notes"),
                        ]
                    )
                ],
                alignment=ft.MainAxisAlignment.SPACE_AROUND,
            ),
        )
