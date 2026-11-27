from __future__ import annotations

import flet as ft

from .constants import (
    LIGHT, DARK,
    GRAD_GREEN, GRAD_WARM, GRAD_PINK,
    RADIUS_CARD, RADIUS_CARD_SM, RADIUS_INPUT, RADIUS_MODAL, RADIUS_PILL,
)


def colors(dark: bool) -> dict:
    return DARK if dark else LIGHT


def soft_shadow(dark: bool, blur: float = 24, y: float = 8, opacity: float = 0.04):
    """Barely visible card shadow per design system."""
    c = colors(dark)["shadow"]
    return ft.BoxShadow(
        blur_radius=blur,
        spread_radius=0,
        offset=ft.Offset(0, y),
        color=ft.Colors.with_opacity(0.10 if dark else opacity, c),
    )


def menu_shadow(dark: bool):
    c = colors(dark)["shadow"]
    return ft.BoxShadow(
        blur_radius=32,
        spread_radius=0,
        offset=ft.Offset(0, 12),
        color=ft.Colors.with_opacity(0.18 if dark else 0.10, c),
    )


def modal_shadow(dark: bool):
    c = colors(dark)["shadow"]
    return ft.BoxShadow(
        blur_radius=64,
        spread_radius=0,
        offset=ft.Offset(0, 24),
        color=ft.Colors.with_opacity(0.28 if dark else 0.16, c),
    )


def glow_shadow(color: str, blur: float = 16, opacity: float = 0.25):
    return ft.BoxShadow(
        blur_radius=blur,
        spread_radius=0,
        offset=ft.Offset(0, 2),
        color=ft.Colors.with_opacity(opacity, color),
    )


def accent_gradient():
    return ft.LinearGradient(
        begin=ft.Alignment(-1, 0),
        end=ft.Alignment(1, 0),
        colors=["#7441E8", "#9254F4", "#B552CA"],
    )


def soft_bg_gradient(dark: bool):
    C = colors(dark)
    return None  # flat page bg per design system — use C["bg"]


def card_gradient(dark: bool):
    """Neutral surface for standard cards — flat surface tone."""
    C = colors(dark)
    return ft.LinearGradient(
        begin=ft.Alignment(-1, -1),
        end=ft.Alignment(1, 1),
        colors=["#211D32" if dark else "#FFFFFF", C["surface"]],
    )


def metric_gradient(kind: str = "green", dark: bool = False) -> ft.LinearGradient:
    stops = {
        "green": GRAD_GREEN,
        "warm": GRAD_WARM,
        "pink": GRAD_PINK,
    }.get(kind, GRAD_GREEN)
    if dark:
        # muted character in dark theme
        stops = [ft.Colors.with_opacity(0.55, c) if isinstance(c, str) else c for c in stops]
    return ft.LinearGradient(
        begin=ft.Alignment(-1, -1),
        end=ft.Alignment(1, 1),
        colors=list(stops),
    )


def scale(page_width: float | None, base: float) -> float:
    """Adaptive font/size based on window width."""
    w = page_width or 1200
    if w < 700:
        return base * 0.88
    if w < 1000:
        return base * 0.94
    if w > 1600:
        return base * 1.08
    return base


def is_mobile(width: float | None) -> bool:
    return (width or 1200) < 700


def is_tablet(width: float | None) -> bool:
    w = width or 1200
    return 700 <= w < 1000


def content_max_width(width: float | None) -> float | None:
    """Center content up to 1280 on desktop."""
    w = width or 1200
    if w >= 1000:
        return 1280
    return None
