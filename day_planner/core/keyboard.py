"""Application keyboard shortcuts."""


def handle_keyboard(app, e):
    key = e.key.lower()

    if key == "escape" and app._dialogs:
        app._close_dialog(app._dialogs[-1])
        return

    if app._dialogs or app.state.navigation.editing_text:
        return

    if e.ctrl and key in ("1", "2", "3", "4"):
        app._switch(int(key) - 1)

    elif e.ctrl and key == "n":
        create_item(app)

    elif e.ctrl and key == "z":
        app.undo()


def create_item(app):
    if app.state.navigation.tab == 1:
        from ..views.event_editor import open_event_dialog

        open_event_dialog(app, None, app.state.calendar.selected_day)

    elif app.state.navigation.tab == 2:
        from ..views.habits import _habit_dialog

        _habit_dialog(app)

    elif app.state.navigation.tab == 3:
        app.current_note_id = app.db.add_note(
            app.t("new_note") or app.w("Новая заметка", "New note"),
            "",
        )
        app._render_body()

    else:
        from ..views.task_editor import edit_task

        edit_task(app)
