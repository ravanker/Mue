from __future__ import annotations

import flet as ft

from ..constants import LEGEND
from ..theme import (
    accent_gradient,
    colors,
    glow_shadow,
    soft_shadow,
)


def card(
    dark: bool, content, *, padding=24, radius=28, expand=None, width=None, height=None
):
    C = colors(dark)
    return ft.Container(
        content=content,
        bgcolor=C["surface"],
        border_radius=radius,
        border=ft.border.all(1, C["border"]),
        shadow=soft_shadow(dark),
        padding=padding,
        expand=expand,
        width=width,
        height=height,
    )


def section_title(
    text: str, dark: bool, fs: float = 16, action: ft.Control | None = None
):
    C = colors(dark)
    row = ft.Row(
        [
            ft.Text(text, size=fs, weight=ft.FontWeight.BOLD, color=C["text"]),
            ft.Container(expand=True),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    if action:
        row.controls.append(action)
    return ft.Column(
        [
            row,
            ft.Container(
                height=3,
                border_radius=2,
                gradient=accent_gradient(),
                margin=ft.margin.only(top=8, bottom=4),
            ),
        ],
        spacing=0,
    )


def event_tile(row, dark: bool, on_edit, on_delete, fs: float = 14):
    """Compact event: colored bar + time chip + title (no category / recurrence labels)."""
    C = colors(dark)
    tag_color: str = LEGEND.get(row["tag"], C["accent"]) or C["accent"]

    return ft.Container(
        content=ft.Row(
            [
                ft.Container(
                    width=5,
                    border_radius=3,
                    bgcolor=tag_color,
                    shadow=glow_shadow(tag_color, blur=12, opacity=0.45),
                ),
                ft.Container(
                    content=ft.Text(
                        row["time"],
                        size=fs - 2,
                        weight=ft.FontWeight.BOLD,
                        color=tag_color,
                    ),
                    bgcolor=C["accent_soft"],
                    padding=ft.padding.symmetric(horizontal=10, vertical=4),
                    border_radius=10,
                ),
                ft.Text(
                    row["title"],
                    size=fs,
                    weight=ft.FontWeight.W_600,
                    color=C["text"],
                    expand=True,
                ),
                ft.IconButton(
                    icon=ft.Icons.EDIT_OUTLINED,
                    icon_size=18,
                    icon_color=C["text_sec"],
                    on_click=lambda e, r=row: on_edit(r),
                ),
                ft.IconButton(
                    icon=ft.Icons.CLOSE,
                    icon_size=18,
                    icon_color=C["danger"],
                    on_click=lambda e, r=row: on_delete(r),
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=10,
        ),
        bgcolor=C["surface_2"],
        border_radius=20,
        padding=ft.padding.symmetric(horizontal=12, vertical=10),
        border=ft.border.all(1, C["border"]),
        shadow=soft_shadow(dark, blur=14, y=4, opacity=0.06),
    )


def event_hour_row(row, dark: bool, on_edit, on_delete, fs: float = 13):
    """Desktop calendar: one event as a full-width hour row."""
    C = colors(dark)
    tag_color: str = LEGEND.get(row["tag"], C["accent"]) or C["accent"]
    return ft.Container(
        content=ft.Row(
            [
                ft.Container(
                    content=ft.Text(
                        row["time"], size=fs, weight=ft.FontWeight.BOLD, color=tag_color
                    ),
                    width=52,
                ),
                ft.Container(
                    width=4,
                    height=36,
                    border_radius=2,
                    bgcolor=tag_color,
                    shadow=glow_shadow(tag_color, 10, 0.4),
                ),
                ft.Text(
                    row["title"],
                    size=fs,
                    weight=ft.FontWeight.W_600,
                    color=C["text"],
                    expand=True,
                ),
                ft.IconButton(
                    icon=ft.Icons.EDIT_OUTLINED,
                    icon_size=16,
                    icon_color=C["text_sec"],
                    on_click=lambda e, r=row: on_edit(r),
                ),
                ft.IconButton(
                    icon=ft.Icons.CLOSE,
                    icon_size=16,
                    icon_color=C["danger"],
                    on_click=lambda e, r=row: on_delete(r),
                ),
            ],
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        bgcolor=C["surface_2"],
        border_radius=14,
        padding=ft.padding.symmetric(horizontal=12, vertical=8),
        border=ft.border.all(1, C["border"]),
    )


def pill_button(text: str, dark: bool, on_click, primary=True, fs: float = 13):
    C = colors(dark)
    return ft.Container(
        content=ft.Text(
            text,
            size=fs,
            weight=ft.FontWeight.W_500,
            color=C["accent_text"] if primary else C["text"],
        ),
        bgcolor=C["accent"] if primary else C["surface_2"],
        padding=ft.padding.symmetric(horizontal=18, vertical=12),
        border_radius=999,
        border=None if primary else ft.border.all(1, C["border"]),
        on_click=on_click,
        height=48,
        alignment=ft.Alignment(0, 0),
    )


def tag_chip(
    tag: str,
    active: bool,
    dark: bool,
    on_click,
    fs: float = 11,
    label: str | None = None,
):
    color = LEGEND.get(tag, "#4F46E5")
    C = colors(dark)
    text = label if label is not None else tag
    return ft.Container(
        content=ft.Row(
            [
                ft.Container(
                    width=8,
                    height=8,
                    border_radius=4,
                    bgcolor=color,
                    shadow=glow_shadow(color, 8, 0.5) if active else None,
                ),
                ft.Text(text, size=fs, color=C["text"] if active else C["text_sec"]),
            ],
            spacing=6,
            tight=True,
        ),
        padding=ft.padding.symmetric(horizontal=10, vertical=6),
        border_radius=999,
        bgcolor=C["accent_soft"] if active else C["surface"],
        border=ft.border.all(1, color if active else C["border"]),
        on_click=on_click,
    )
