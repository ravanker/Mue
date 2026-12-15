"""Tray lifecycle without relying on a Windows desktop or event loop."""

from types import SimpleNamespace
from unittest.mock import Mock

from day_planner.tray import TrayController


def make_tray(ready=True, setting="1"):
    page = SimpleNamespace(
        window=SimpleNamespace(
            visible=True, skip_task_bar=False, prevent_close=True, to_front=Mock(), destroy=Mock()
        ),
        update=Mock(),
    )
    db = SimpleNamespace(get_setting=Mock(return_value=setting), close=Mock())
    app = SimpleNamespace(
        page=page, db=db, state=SimpleNamespace(session=SimpleNamespace(alive=True))
    )
    tray = TrayController(app)
    tray.icon = SimpleNamespace(stop=Mock(), notify=Mock())
    tray.ready = ready
    return tray


def test_close_to_tray_and_restore():
    tray = make_tray()
    tray.on_window_event(SimpleNamespace(data="close"))
    assert tray.hidden and not tray.app.page.window.visible
    assert tray.app.page.window.skip_task_bar
    assert tray.app.state.session.alive
    tray.show()
    assert tray.app.page.window.visible and not tray.app.page.window.skip_task_bar
    tray.app.page.window.to_front.assert_called_once()


def test_close_without_ready_tray_exits_instead_of_trapping_window():
    tray = make_tray(ready=False)
    tray.on_window_event(SimpleNamespace(data="close"))
    tray.app.page.window.destroy.assert_called_once()
    tray.app.db.close.assert_called_once()


def test_close_with_disabled_tray_exits():
    tray = make_tray(setting="0")
    tray.on_window_event(SimpleNamespace(data="close"))
    tray.app.page.window.destroy.assert_called_once()


def test_tray_notification():
    tray = make_tray()
    tray.notify("Напоминание")
    tray.icon.notify.assert_called_once_with("Напоминание", "Mue")
