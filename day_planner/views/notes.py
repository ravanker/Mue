"""Selection only replaces the editor; the note list retains its scroll position."""

import flet as ft

from .ui import empty, icon_button, label, panel


def build_notes(app):
    C = app.C()
    notes = list(app.db.get_notes())
    rows = {}
    title_labels = {}
    previews = {}
    if not any(n["id"] == app.current_note_id for n in notes):
        app.current_note_id = notes[0]["id"] if notes else None
    editor_host = ft.Container(expand=True)
    listing = ft.ListView(
        expand=True,
        spacing=8,
        on_scroll=lambda e: setattr(app, "note_scroll", e.pixels),
        on_scroll_interval=100,
    )

    def select(nid):
        app.current_note_id = nid
        for key, row in rows.items():
            row.bgcolor = C["accent_soft"] if key == nid else C["surface_2"]
            row.border = ft.border.all(1, C["accent_2"] if key == nid else C["border"])
        editor_host.content = editor()
        app.page.update()

    def make_row(n):
        nid = n["id"]
        name = label(
            app,
            n["title"] or app.t("untitled"),
            14,
            bold=True,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        preview = label(
            app,
            (n["content"] or "").replace("\n", " "),
            12,
            True,
            max_lines=2,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        title_labels[nid] = name
        previews[nid] = preview
        control = ft.Container(
            key=f"note-{nid}",
            padding=14,
            border_radius=14,
            bgcolor=C["accent_soft"] if nid == app.current_note_id else C["surface_2"],
            border=ft.border.all(
                1, C["accent_2"] if nid == app.current_note_id else C["border"]
            ),
            on_click=lambda e: select(nid),
            content=ft.Column([name, preview], spacing=6),
        )
        rows[nid] = control
        return control

    def add(e):
        nid = app.db.add_note(app.t("new_note"), "")
        n = app.db.get_note(nid)
        listing.controls.insert(0, make_row(n))
        select(nid)

    def editor():
        current = app.db.get_note(app.current_note_id) if app.current_note_id else None
        if not current:
            return empty(app, "Место для ваших идей", "Создайте заметку", add)
        nid = current["id"]
        title = ft.TextField(
            value=current["title"],
            hint_text="Название",
            border=ft.InputBorder.NONE,
            text_size=app.fs(23),
            color=C["text"],
            expand=True,
        )
        body = ft.TextField(
            value=current["content"],
            hint_text="Запишите мысль…",
            border=ft.InputBorder.NONE,
            multiline=True,
            expand=True,
            min_lines=1,
            max_lines=None,
            text_size=app.fs(16),
            color=C["text"],
        )

        def save(e):
            app.db.update_note(nid, title.value or "", body.value or "")
            title_labels[nid].value = title.value or app.t("untitled")
            previews[nid].value = (body.value or "").replace("\n", " ")
            app.page.update()

        title.on_change = save
        body.on_change = save
        for control in (title, body):
            control.on_focus = lambda e: setattr(
                app.state.navigation, "editing_text", True
            )
            control.on_blur = lambda e: setattr(
                app.state.navigation, "editing_text", False
            )

        def remove(e):
            index = listing.controls.index(rows[nid])
            app.db.delete_note(nid)
            listing.controls.pop(index)
            rows.pop(nid)
            remaining = list(rows)
            select(remaining[min(index, len(remaining) - 1)] if remaining else None)

            def undo(e):
                if app.db.undo_delete():
                    n = app.db.get_note(nid)
                    if n:
                        listing.controls.insert(
                            min(index, len(listing.controls)), make_row(n)
                        )
                        select(nid)

            app.toast("Удалено", "Отменить", undo)

        return ft.Column(
            [
                ft.Row(
                    [
                        title,
                        icon_button(
                            app, ft.Icons.DELETE_OUTLINE, "Удалить заметку", remove
                        ),
                    ]
                ),
                ft.Divider(color=C["border"]),
                body,
            ],
            expand=True,
            spacing=12,
        )

    listing.controls = [make_row(n) for n in notes]
    editor_host.content = editor()
    side = panel(
        app,
        None,
        ft.Icons.STICKY_NOTE_2_OUTLINED,
        listing,
        [icon_button(app, ft.Icons.ADD, "Новая заметка", add)],
    )
    edit = panel(app, None, None, editor_host, tone="pink")
    if app.is_mobile():
        side.expand = 3
        edit.expand = 7
        return ft.Column([side, edit], expand=True, spacing=14)
    side.expand = 3
    edit.expand = 7
    return ft.Row(
        [side, edit],
        expand=True,
        spacing=20,
        vertical_alignment=ft.CrossAxisAlignment.STRETCH,
    )
