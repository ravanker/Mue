"""Periodic application background tasks."""
import asyncio
import logging

from ..database import Database
from ..reminders import dispatch, sync

logger = logging.getLogger(__name__)

class BackgroundTasks:
    TICK_INTERVAL = 1
    REMINDER_INTERVAL = 20

    def __init__(self, app):
        self.app = app
        self.reminder_tick = 0

    async def run(self):
        while True:
            await asyncio.sleep(self.TICK_INTERVAL)
            if not self.app.state.session.alive:
                continue
            self.reminder_tick += 1
            if self.reminder_tick >= self.REMINDER_INTERVAL:
                self.reminder_tick = 0
                self.check_reminders()
            self.update_focus()

    
    def check_reminders(self):
        app = self.app

        try:
            if (
                app.db.get_setting(
                    "notifications_enabled", "1"
                ) != "1"
            ):
                return

            reminder_db = (
                Database(app.db.path)
                if str(app.db.path) != ":memory:"
                else app.db
            )

            try:
                sync(reminder_db)

                dispatch(
                    reminder_db,
                    app.toast,
                    on_notification=app.reminder_notice,
                )

            finally:
                if reminder_db is not app.db:
                    reminder_db.close()

        except Exception:
            logger.exception(
                "Reminder dispatch failed"
            )


    def update_focus(self):
        app = self.app
        if app.focus_timer.tick():
            app.toast(app.w('Фокус-сессия завершена. Сделайте перерыв.', 'Focus session complete. Take a break.'))
            app._render_body()
            return
        if not app.focus_timer.running:
            return
        sec = app.focus_timer.seconds()
        if app._timer_control is not None:
            app._timer_control.value = f'{sec // 60:02}:{sec % 60:02}'
            app._timer_control.update()
        if app._timer_ring is not None:
            app._timer_ring.value = app.focus_timer.progress
            app._timer_ring.update()
