"""Optional Windows notification-area integration."""

from __future__ import annotations

import logging
import sys
import threading

logger = logging.getLogger(__name__)


class TrayController:
    """Keep the app alive when hidden, without blocking Flet's event loop."""

    def __init__(self, app):
        self.app = app
        self.icon = None
        self.ready = False
        self.hidden = False
        self._stopping = False

    def start(self):
        if sys.platform != "win32":
            return False
        try:
            import pystray
            from PIL import Image, ImageDraw

            image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            draw = ImageDraw.Draw(image)
            draw.rounded_rectangle((2, 2, 62, 62), radius=17, fill="#F36D21")
            draw.line(
                [(12, 45), (23, 18), (32, 37), (41, 18), (52, 45)],
                fill="white",
                width=6,
                joint="curve",
            )
            menu = pystray.Menu(
                pystray.MenuItem("Открыть Mue", self._request_show, default=True),
                pystray.MenuItem("Выход", self._request_exit),
            )
            icon = pystray.Icon("mue", image, "Mue — планировщик", menu)
            self.icon = icon

            # The setup callback fires only after the backend has started.
            def setup(active_icon):
                active_icon.visible = True
                self.ready = True

            thread = threading.Thread(target=self._run, args=(setup,), daemon=True, name="mue-tray")
            thread.start()
            return True
        except Exception:
            logger.exception("Could not start Windows tray")
            self.icon = None
            return False

    def _run(self, setup):
        try:
            self.icon.run(setup=setup)
        except Exception:
            logger.exception("Windows tray stopped unexpectedly")
        finally:
            self.ready = False
            if self.hidden and not self._stopping:
                self._schedule(self.show)

    def _schedule(self, operation):
        async def run():
            operation()

        try:
            self.app.page.run_task(run)
        except Exception:
            logger.exception("Could not schedule tray action")

    def _request_show(self, icon=None, item=None):
        self._schedule(self.show)

    def _request_exit(self, icon=None, item=None):
        self._schedule(self.exit)

    def on_window_event(self, event):
        if str(event.data).lower() == "close":
            if self.ready and self.app.db.get_setting("tray_enabled", "1") == "1":
                self.hide()
            else:
                self.exit()

    def hide(self):
        self.hidden = True
        self.app.page.window.skip_task_bar = True
        self.app.page.window.visible = False
        self.app.page.update()

    def show(self):
        self.hidden = False
        window = self.app.page.window
        window.visible = True
        window.skip_task_bar = False
        self.app.page.update()
        window.to_front()

    def notify(self, text):
        if not self.ready or self.icon is None:
            raise RuntimeError("Значок Mue в трее недоступен")
        self.icon.notify(text, "Mue")

    def exit(self):
        self._stopping = True
        self.app.state.session.alive = False
        if self.icon is not None:
            self.icon.stop()
        self.app.db.close()
        self.app.page.window.prevent_close = False
        self.app.page.window.destroy()
