"""Shared neon / daylight design tokens and surfaces."""

from __future__ import annotations

import flet as ft

from .constants import DARK, LIGHT

DARK.update(
    bg="#080912",
    surface="#151624",
    surface_2="#10111D",
    elevated="#222238",
    border="#3C355A",
    accent="#8747ED",
    accent_2="#D0ADFF",
    accent_soft="#33224F",
    text="#FAF7FF",
    text_sec="#C3BCD6",
    text_muted="#ABA2BF",
    nav="#141322",
)
LIGHT.update(
    bg="#E7F3FC",
    surface="#FCFEFF",
    surface_2="#F0F7FC",
    elevated="#FFFFFF",
    border="#D4E5F0",
    accent="#397DA1",
    accent_2="#376F8B",
    accent_soft="#DCEEF8",
    text="#263A4C",
    text_sec="#526B7C",
    text_muted="#627989",
    nav="#EAF5FD",
    focus="#367EA2",
)


def colors(dark):
    return DARK if dark else LIGHT


def glow_shadow(color, blur=20, opacity=0.24):
    return ft.BoxShadow(
        blur_radius=blur,
        spread_radius=0,
        offset=ft.Offset(0, 3),
        color=ft.Colors.with_opacity(opacity, color),
    )


def soft_shadow(dark, blur=24, y=8, opacity=0.08):
    return ft.BoxShadow(
        blur_radius=blur,
        offset=ft.Offset(0, y),
        color=ft.Colors.with_opacity(0.24 if dark else opacity, "#110624"),
    )


def menu_shadow(dark):
    return soft_shadow(dark, 32, 12, 0.14)


def modal_shadow(dark):
    return soft_shadow(dark, 48, 16, 0.22)


def accent_gradient(dark=True):
    return ft.LinearGradient(
        begin=ft.Alignment(-1, -1),
        end=ft.Alignment(1, 1),
        colors=["#6330C2", "#A139D0", "#AE308D"]
        if dark
        else ["#397DA1", "#4A7399", "#706F9E"],
    )


def soft_bg_gradient(dark):
    return ft.LinearGradient(
        begin=ft.Alignment(-1, -1),
        end=ft.Alignment(1, 1),
        colors=["#17102B", "#080912", "#10152A"]
        if dark
        else ["#DDEFFD", "#F1FAFF", "#EDE5FA"],
        stops=[0, 0.55, 1],
    )


def card_gradient(dark, tone="violet"):
    starts = {
        "violet": ("#32234C", "#F3F1FD"),
        "pink": ("#40203E", "#FCEFFC"),
        "blue": ("#1B304B", "#E9F7FF"),
        "teal": ("#193C40", "#ECFAFA"),
    }
    a = starts.get(tone, starts["violet"])[0 if dark else 1]
    return ft.LinearGradient(
        begin=ft.Alignment(-1, -1),
        end=ft.Alignment(1, 1),
        colors=[a, colors(dark)["surface"], colors(dark)["surface"]],
        stops=[0, 0.62, 1],
    )


def metric_gradient(kind="green", dark=False):
    return card_gradient(
        dark, {"green": "teal", "warm": "blue", "pink": "pink"}.get(kind, "violet")
    )


def scale(width, base):
    return base


def is_mobile(width):
    return (width or 1280) < 700


def is_tablet(width):
    return 700 <= (width or 1280) < 1000


def content_max_width(width):
    return None
