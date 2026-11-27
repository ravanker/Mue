"""Settings / profile tab."""
from __future__ import annotations

from typing import TYPE_CHECKING

import flet as ft

from ..theme import soft_shadow
from ..constants import RADIUS_CARD, RADIUS_PILL

if TYPE_CHECKING:
    from ..app import DayApp


def build_settings(app: "DayApp") -> ft.Control:
    C = app.C()
    fs = app.fs

    def section_card(title: str, body: list[ft.Control]) -> ft.Container:
        return ft.Container(
            content=ft.Column(
                [
                    ft.Text(title, size=fs(18), weight=ft.FontWeight.W_500, color=C["text"]),
                    *body,
                ],
                spacing=16,
            ),
            bgcolor=C["surface"],
            border_radius=RADIUS_CARD,
            padding=24,
            border=ft.border.all(1, C["border"]),
            shadow=soft_shadow(app.dark),
        )

    def theme_chip(pref: str, label: str) -> ft.Container:
        active = app.theme_pref == pref
        return ft.Container(
            content=ft.Text(
                label,
                size=14,
                weight=ft.FontWeight.W_500,
                color=C["accent_text"] if active else C["text"],
            ),
            padding=ft.padding.symmetric(horizontal=16, vertical=10),
            border_radius=RADIUS_PILL,
            bgcolor=C["accent"] if active else C["surface_2"],
            border=ft.border.all(1, C["accent"] if active else C["border"]),
            on_click=lambda e, p=pref: app.set_theme_pref(p),
        )

    def lang_chip(code: str, label: str) -> ft.Container:
        active = app.lang == code
        return ft.Container(
            content=ft.Text(
                label,
                size=14,
                weight=ft.FontWeight.W_500,
                color=C["accent_text"] if active else C["text"],
            ),
            padding=ft.padding.symmetric(horizontal=16, vertical=10),
            border_radius=RADIUS_PILL,
            bgcolor=C["accent"] if active else C["surface_2"],
            border=ft.border.all(1, C["accent"] if active else C["border"]),
            on_click=lambda e, c=code: _set_lang(app, c),
        )

    profile = section_card(
        app.t("profile"),
        [
            ft.Row(
                [
                    ft.Container(
                        content=ft.Text("U", size=22, weight=ft.FontWeight.W_500, color=C["accent_text"]),
                        width=56,
                        height=56,
                        border_radius=999,
                        bgcolor=C["accent"],
                        alignment=ft.Alignment(0, 0),
                    ),
                    ft.Column(
                        [
                            ft.Text("Мой профиль", size=16, weight=ft.FontWeight.W_500, color=C["text"]),
                            ft.Text("Личное пространство Mue", size=13, color=C["text_sec"]),
                        ],
                        spacing=2,
                    ),
                ],
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        ],
    )

    appearance = section_card(
        app.t("appearance"),
        [
            ft.Text(app.t("theme"), size=14, color=C["text_sec"]),
            ft.Row(
                [
                    theme_chip("light", app.t("theme_light")),
                    theme_chip("dark", app.t("theme_dark")),
                    theme_chip("system", app.t("theme_system")),
                ],
                spacing=8,
                wrap=True,
            ),
            ft.Text(app.t("language"), size=14, color=C["text_sec"]),
            ft.Row(
                [
                    lang_chip("en", "English"),
                    lang_chip("ru", "Русский"),
                ],
                spacing=8,
            ),
        ],
    )

    voice = section_card(
        "Кэтнисс",
        [
            ft.Text(
                "Голосовой помощник · нажмите микрофон в шапке",
                size=14,
                color=C["text_sec"],
            ) if app.lang == "ru" else ft.Text(
                "Voice assistant · use the mic in the header",
                size=14,
                color=C["text_sec"],
            ),
            ft.Text(app._voice_status.value or "Готов к работе", color=C["text_sec"], size=13),
        ],
    )

    return ft.Column(
        [
            ft.Text(
                app.t("settings"),
                size=fs(28) if app.is_mobile() else fs(36),
                weight=ft.FontWeight.W_500,
                color=C["text"],
            ),
            profile,
            appearance,
            voice,
        ],
        spacing=24,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )


def _set_lang(app: "DayApp", code: str) -> None:
    app.lang = code
    app.db.set_setting("lang", code)
    app.refresh()
