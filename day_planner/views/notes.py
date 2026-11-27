"""Notes tab: list + editor."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

import flet as ft

from ..theme import colors, soft_shadow, glow_shadow, card_gradient

if TYPE_CHECKING:
    from ..app import DayApp


def build_notes(app: "DayApp") -> ft.Control:
    C = app.C()
    fs = app.fs
    notes = app.db.get_notes(app.note_search)
    if app.current_note_id is None and notes:
        app.current_note_id = notes[0]["id"]
    current = app.db.get_note(app.current_note_id) if app.current_note_id else None

    list_items: list[ft.Control] = []
    for n in notes:
        sel = n["id"] == app.current_note_id
        preview = (n["content"] or "").replace("\n", " ")[:40]
        try:
            ds = datetime.fromisoformat(n["updated_at"]).strftime("%d.%m.%Y")
        except Exception:
            ds = ""
        list_items.append(ft.Container(
            content=ft.Column([
                ft.Text(n["title"] or app.t("untitled"), size=fs(13),
                        weight=ft.FontWeight.BOLD, color=C["text"]),
                ft.Text(f"{ds}  ·  {preview}…", size=fs(11), color=C["text_sec"]),
            ], spacing=2),
            padding=12, border_radius=14,
            bgcolor=C["accent_soft"] if sel else None,
            shadow=glow_shadow(C["accent"], 12, 0.2) if sel else None,
            on_click=lambda e, nid=n["id"]: _load_note(app, nid),
        ))

    search = ft.TextField(
        value=app.note_search, hint_text=app.t("search_notes"), dense=True, border_radius=12,
        border_color=C["border"], focused_border_color=C["accent"],
        bgcolor=C["surface_2"], text_size=fs(13), color=C["text"],
        on_submit=lambda e: _on_note_search_submit(app, e), content_padding=10,
    )

    side = ft.Container(
        content=ft.Column([
            ft.Row([
                ft.Text(app.t("notes"), size=fs(17), weight=ft.FontWeight.BOLD, color=C["text"]),
                ft.Container(expand=True),
                ft.IconButton(icon=ft.Icons.ADD, icon_color=C["accent"], on_click=lambda e: _add_note(app)),
            ]),
            search,
            ft.ListView(controls=list_items, spacing=4, expand=True),
        ], spacing=10, expand=True),
        width=280, gradient=card_gradient(app.dark), border_radius=28,
        border=ft.border.all(1, C["border"]), shadow=soft_shadow(app.dark), padding=14,
    )

    title_field = ft.TextField(
        value=current["title"] if current else "",
        border=ft.InputBorder.NONE, text_size=fs(22),
        text_style=ft.TextStyle(weight=ft.FontWeight.BOLD, size=fs(22), color=C["text"]),
        color=C["text"], on_change=lambda e: _save_note_title(app, e), expand=True,
    )
    body_field = ft.TextField(
        value=current["content"] if current else "",
        border=ft.InputBorder.NONE, multiline=True, min_lines=18,
        text_size=fs(14), color=C["text"], on_change=lambda e: _save_note_body(app, e), expand=True,
    )
    date_lbl = ""
    if current:
        try:
            date_lbl = datetime.fromisoformat(current["updated_at"]).strftime("%d.%m.%Y %H:%M")
        except Exception:
            pass

    editor = ft.Container(
        content=ft.Column([
            ft.Row([
                title_field,
                ft.Container(
                    content=ft.Row([
                        ft.Container(width=8, height=8, border_radius=4, bgcolor=C["danger"]),
                        ft.Text(app.t("delete"), size=fs(12), color=C["text"]),
                    ], spacing=6, tight=True),
                    padding=ft.padding.symmetric(horizontal=12, vertical=8),
                    border_radius=20,
                    bgcolor=C["danger_soft"],
                    border=ft.border.all(1.5, C["danger"]),
                    on_click=lambda e: _delete_note(app),
                ),
            ], vertical_alignment=ft.CrossAxisAlignment.START),
            ft.Text(date_lbl, size=fs(12), color=C["text_sec"]),
            body_field,
        ], spacing=8, expand=True),
        expand=True, gradient=card_gradient(app.dark), border_radius=28,
        border=ft.border.all(1, C["border"]), shadow=soft_shadow(app.dark), padding=16,
    )
    if app.is_mobile():
        side.width = None
        side.height = 220
        editor.height = 480
        editor.expand = False
        return ft.Column([side, editor],spacing=16,scroll=ft.ScrollMode.AUTO,expand=True)
    return ft.Row([side, editor], spacing=20, expand=True)


def _on_note_search_submit(app: "DayApp", e):
    app.note_search = e.control.value or ""
    app._render_body()


def _load_note(app: "DayApp", nid: int):
    app.current_note_id = nid
    app._render_body()


def _add_note(app: "DayApp", e=None):
    app.current_note_id = app.db.add_note(app.t("new_note"), "")
    app._render_body()


def _delete_note(app: "DayApp", e=None):
    if app.current_note_id is not None:
        app.confirm_delete("Удалить заметку?", lambda: _delete_note_confirmed(app))


def _delete_note_confirmed(app: "DayApp"):

    if app.current_note_id is None:
        return
    app.db.delete_note(app.current_note_id)
    app.current_note_id = None
    notes = app.db.get_notes()
    if notes:
        app.current_note_id = notes[0]["id"]
    app._render_body()


def _save_note_title(app: "DayApp", e):
    if app.current_note_id is None:
        return
    note = app.db.get_note(app.current_note_id)
    if note:
        app.db.update_note(app.current_note_id, e.control.value or "", note["content"] or "")


def _save_note_body(app: "DayApp", e):
    if app.current_note_id is None:
        return
    note = app.db.get_note(app.current_note_id)
    if note:
        app.db.update_note(app.current_note_id, note["title"] or "", e.control.value or "")
