"""Local profile and live theme/language switches."""

import re

import flet as ft

from ..theme import accent_gradient, card_gradient, glow_shadow
from .ui import field, label, primary


def build_settings(app):
    C = app.C()
    if app.profile_draft is None:
        app.profile_draft = {
            "name": app.db.get_setting("profile_name", ""),
            "email": app.db.get_setting("profile_email", ""),
        }
    draft = app.profile_draft
    name = field(
        app,
        app.w("Имя пользователя", "Your name"),
        draft["name"],
        max_length=60,
        on_change=lambda e: draft.update(name=e.control.value),
    )
    email = field(
        app,
        app.w("Электронная почта", "Email address"),
        draft["email"],
        keyboard_type=ft.KeyboardType.EMAIL,
        on_change=lambda e: draft.update(email=e.control.value),
    )
    saved_name = app.db.get_setting("profile_name", "")
    saved_email = app.db.get_setting("profile_email", "")

    def save(e):
        n = (name.value or "").strip()
        mail = (email.value or "").strip()
        name.error_text = None if n else app.w("Введите имя", "Enter your name")
        email.error_text = (
            None
            if (not mail or re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", mail))
            else app.w("Проверьте адрес почты", "Check the email address")
        )
        if name.error_text or email.error_text:
            app.page.update()
            return
        app.db.set_setting("profile_name", n)
        app.db.set_setting("profile_email", mail)
        app.profile_draft = {"name": n, "email": mail}
        app._render_body()
        app.toast(app.w("Профиль сохранён", "Profile saved"))

    identity = ft.Container(
        padding=24,
        border_radius=22,
        gradient=card_gradient(app.dark, "pink"),
        border=ft.border.all(1, C["border"]),
        content=ft.Row(
            [
                ft.Container(
                    width=72,
                    height=72,
                    border_radius=24,
                    gradient=accent_gradient(),
                    shadow=glow_shadow("#D369F7", opacity=0.24 * app.neon()),
                    alignment=ft.Alignment(0, 0),
                    content=ft.Text(
                        (saved_name[:1] or "M").upper(), size=32, color="#FFFFFF"
                    ),
                ),
                ft.Column(
                    [
                        label(
                            app,
                            saved_name or app.w("Ваш профиль", "Your profile"),
                            24,
                            bold=True,
                        ),
                        label(
                            app,
                            saved_email
                            or app.w(
                                "Добавьте имя и почту ниже",
                                "Add your name and email below",
                            ),
                            14,
                            True,
                        ),
                        label(
                            app,
                            app.w("Личное пространство Mue", "Your Mue workspace"),
                            12,
                            True,
                        ),
                    ],
                    spacing=6,
                    expand=True,
                ),
            ],
            spacing=20,
        ),
    )
    form = ft.Container(
        padding=24,
        border_radius=22,
        gradient=card_gradient(app.dark),
        border=ft.border.all(1, C["border"]),
        content=ft.Column(
            [
                label(
                    app, app.w("Личные данные", "Personal information"), 18, bold=True
                ),
                name,
                email,
                label(
                    app,
                    app.w(
                        "Данные сохраняются на этом устройстве. Почта используется только в вашем профиле.",
                        "Saved on this device. The email is used only in your local profile.",
                    ),
                    12,
                    True,
                ),
                primary(app, app.t("save"), save, ft.Icons.CHECK),
            ],
            spacing=18,
        ),
    )
    theme_switch = ft.Switch(
        value=app.dark,
        active_color=C["accent_2"],
        label=app.w("Тёмная тема", "Dark theme"),
        on_change=lambda e: app.set_theme_pref("dark" if e.control.value else "light"),
    )
    language_switch = ft.Switch(
        value=app.lang == "en",
        active_color=C["accent_2"],
        label="English",
        on_change=lambda e: app._toggle_lang(),
    )

    def preview(dark):
        return ft.Container(
            width=120,
            height=72,
            padding=10,
            border_radius=12,
            bgcolor="#141020" if dark else "#F6EEFF",
            border=ft.border.all(1, C["border"]),
            content=ft.Row(
                [
                    ft.Container(width=12, border_radius=4, bgcolor="#A567F5"),
                    ft.Column(
                        [
                            ft.Container(
                                height=10, width=70, border_radius=4, bgcolor="#713CC0"
                            ),
                            ft.Container(
                                height=28,
                                width=70,
                                border_radius=6,
                                bgcolor="#302046" if dark else "#DFCEF5",
                            ),
                        ],
                        spacing=6,
                    ),
                ],
                spacing=8,
            ),
        )

    def preference(key, value):
        app.db.set_setting(key, str(value))
        app.refresh()

    scale = ft.Slider(
        min=1,
        max=1.3,
        divisions=3,
        value=float(app.db.get_setting("text_scale", "1")),
        label="{value}",
        on_change_end=lambda e: preference("text_scale", e.control.value),
    )
    neon = ft.Slider(
        min=0,
        max=1,
        divisions=10,
        value=app.neon(),
        label="{value}",
        on_change_end=lambda e: preference("neon", e.control.value),
    )
    motion = ft.Switch(
        label="Уменьшить движение",
        value=app.reduced_motion(),
        on_change=lambda e: preference("reduced_motion", int(e.control.value)),
    )
    zone = field(
        app, "Часовой пояс IANA", app.db.get_setting("timezone", "Asia/Vladivostok")
    )

    def save_zone(e):
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        zone_name = (zone.value or "").strip()

        try:
            ZoneInfo(zone_name)
        except (ZoneInfoNotFoundError, ValueError):
            zone.error_text = "Например: Asia/Vladivostok"
            app.page.update()
            return

        zone.error_text = None
        preference("timezone", zone_name)

    def missed(e):
        rows = app.db.conn.execute(
            "SELECT title,due_utc FROM reminders WHERE state='missed' ORDER BY due_utc DESC LIMIT 50"
        ).fetchall()
        dialog = ft.AlertDialog(
            title=label(app, "Пропущенные напоминания", 20, bold=True),
            content=ft.Container(
                width=400,
                height=320,
                content=ft.ListView(
                    controls=[
                        label(app, r["title"] + " · " + r["due_utc"][:16]) for r in rows
                    ]
                    or [label(app, "Нет пропущенных напоминаний")]
                ),
            ),
            actions=[
                ft.TextButton("Закрыть", on_click=lambda e: app._close_dialog(dialog))
            ],
        )
        app.open_dialog(dialog)

    appearance = ft.Container(
        padding=24,
        border_radius=22,
        gradient=card_gradient(app.dark, "blue"),
        border=ft.border.all(1, C["border"]),
        content=ft.Column(
            [
                label(app, app.t("appearance"), 18, bold=True),
                ft.Row([preview(False), preview(True)], wrap=True, spacing=12),
                ft.Row(
                    [label(app, app.w("Светлая", "Light"), 14, True), theme_switch],
                    wrap=True,
                ),
                ft.Switch(
                    label="Показывать выполненные привычки",
                    value=app.db.get_setting("show_completed_habits", "1") == "1",
                    on_change=lambda e: preference(
                        "show_completed_habits", int(e.control.value)
                    ),
                ),
                ft.Switch(
                    label="Напоминания",
                    value=app.db.get_setting("notifications_enabled", "1") == "1",
                    on_change=lambda e: preference(
                        "notifications_enabled", int(e.control.value)
                    ),
                ),
                ft.Switch(
                    label="Тихие часы · 22:00–08:00",
                    value=app.db.get_setting("quiet_enabled", "0") == "1",
                    on_change=lambda e: preference(
                        "quiet_enabled", int(e.control.value)
                    ),
                ),
                ft.TextButton(
                    "Проверить уведомление",
                    on_click=lambda e: app.toast("Mue · тестовое напоминание"),
                ),
                ft.TextButton("Пропущенные напоминания", on_click=missed),
                label(app, "Размер текста", 14),
                scale,
                label(app, "Интенсивность неона", 14),
                neon,
                motion,
                zone,
                ft.TextButton("Сохранить часовой пояс", on_click=save_zone),
                ft.Divider(color=C["border"]),
                label(app, app.t("language"), 16, bold=True),
                ft.Row([label(app, "Русский", 14, True), language_switch], wrap=True),
                label(
                    app,
                    app.w(
                        "Оформление и язык применяются сразу.",
                        "Theme and language apply instantly.",
                    ),
                    12,
                    True,
                ),
            ],
            spacing=16,
        ),
    )
    return ft.Column(
        [
            label(app, app.w("Личный кабинет", "My profile"), 28, bold=True),
            identity,
            ft.ResponsiveRow(
                [
                    ft.Container(content=form, col={"xs": 12, "md": 7}),
                    ft.Container(content=appearance, col={"xs": 12, "md": 5}),
                ],
                spacing=20,
                run_spacing=20,
            ),
        ],
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=20,
    )
