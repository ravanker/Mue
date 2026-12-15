"""Reminder scheduling, background ticks, notifications and standalone worker."""

import argparse
import asyncio
import logging
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import flet as ft

from .database import Database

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
            if app.db.get_setting("notifications_enabled", "1") != "1":
                return

            reminder_db = Database(app.db.path) if str(app.db.path) != ":memory:" else app.db

            try:
                sync(reminder_db)

                dispatch(
                    reminder_db,
                    app.tray.notify if app.tray.hidden else app.toast,
                    on_notification=None if app.tray.hidden else app.reminder_notice,
                )

            finally:
                if reminder_db is not app.db:
                    reminder_db.close()

        except Exception:
            logger.exception("Reminder dispatch failed")

    def update_focus(self):
        app = self.app
        if app.focus_timer.tick():
            message = app.w(
                "Фокус-сессия завершена. Сделайте перерыв.",
                "Focus session complete. Take a break.",
            )
            if app.tray.hidden:
                try:
                    app.tray.notify(message)
                except Exception:
                    logger.exception("Could not display focus notification")
            else:
                app.toast(message)
            app._render_body()
            return
        if not app.focus_timer.running:
            return
        sec = app.focus_timer.seconds()
        if app._timer_control is not None:
            app._timer_control.value = f"{sec // 60:02}:{sec % 60:02}"
            app._timer_control.update()
        if app._timer_ring is not None:
            app._timer_ring.value = app.focus_timer.progress
            app._timer_ring.update()


def show_reminder(app, record, text):
    def open_item(e):
        if record["entity"] == "event":
            ds = app.db.resolve_event_date(
                record["entity_id"],
                record["occurrence"],
            )

            app.state.calendar.selected_day = ds

            app.state.calendar.month = date.fromisoformat(ds).replace(day=1)

            app._switch(1)

        elif record["entity"] == "habit":
            app._switch(2)

        else:
            from .views.task_editor import edit_task

            row = next(
                (r for r in app.db.get_todos() if r["id"] == record["entity_id"]),
                None,
            )

            if row:
                edit_task(app, row=row)

    app.page.open(
        ft.SnackBar(
            content=ft.Text(text),
            action="Открыть",
            on_action=open_item,
        )
    )


def utc(value):
    return value.astimezone(timezone.utc).isoformat()


def sync(db, now=None):
    now = now or datetime.now(timezone.utc)
    zone = ZoneInfo(db.get_setting("timezone", "Asia/Vladivostok"))
    today = now.astimezone(zone).date()
    desired = {}
    for e in db.get_events_in_range(
        (today - timedelta(days=1)).isoformat(),
        (today + timedelta(days=35)).isoformat(),
    ):
        if e["reminder_minutes"] is None:
            continue
        at = datetime.fromisoformat(e["occ_date"] + "T" + e["time"]).replace(
            tzinfo=zone
        ) - timedelta(minutes=e["reminder_minutes"])
        desired[("event", e["id"], e["original_date"])] = (utc(at), e["title"])
    for t in db.get_todos():
        if not t["done"] and t["due_at"]:
            desired[("todo", t["id"], "")] = (t["due_at"], t["text"])
    for h in db.get_habits():
        if not h["reminder_time"]:
            continue
        for offset in range(8):
            d = today + timedelta(days=offset)
            ds = d.isoformat()
            if not db.habit_due(h["id"], ds) or db.is_habit_done(h["id"], ds):
                continue
            if h["schedule_kind"] == "quota" and db.habit_week_count(h["id"], d) >= h["quota"]:
                continue
            at = datetime.fromisoformat(ds + "T" + h["reminder_time"]).replace(tzinfo=zone)
            desired[("habit", h["id"], ds)] = (utc(at), h["title"])
    with db.conn:
        for key, (due, title) in desired.items():
            db.conn.execute(
                """INSERT INTO reminders(entity,entity_id,occurrence,due_utc,title) VALUES (?,?,?,?,?)
                ON CONFLICT(entity,entity_id,occurrence) DO UPDATE SET title=excluded.title,
                state=CASE WHEN reminders.due_utc!=excluded.due_utc OR reminders.state='cancelled' THEN 'pending' ELSE reminders.state END,
                due_utc=excluded.due_utc""",
                (*key, due, title),
            )
        for r in db.conn.execute(
            "SELECT * FROM reminders WHERE state IN ('pending','claimed')"
        ).fetchall():
            if (r["entity"], r["entity_id"], r["occurrence"]) not in desired:
                db.conn.execute("UPDATE reminders SET state='cancelled' WHERE id=?", (r["id"],))


def dispatch(db, notify, now=None, on_notification=None):
    now = now or datetime.now(timezone.utc)
    if db.get_setting("notifications_enabled", "1") != "1":
        return
    zone = ZoneInfo(db.get_setting("timezone", "Asia/Vladivostok"))
    hour = now.astimezone(zone).hour
    quiet_start = int(db.get_setting("quiet_start", "22"))
    quiet_end = int(db.get_setting("quiet_end", "8"))
    if db.get_setting("quiet_enabled", "0") == "1" and (
        (quiet_start <= hour < quiet_end)
        if quiet_start < quiet_end
        else (hour >= quiet_start or hour < quiet_end)
    ):
        return
    # Claim before sending: a UI and a worker cannot send the same row concurrently.
    db.conn.execute("BEGIN IMMEDIATE")
    try:
        db.conn.execute(
            "UPDATE reminders SET state='pending' WHERE state='claimed' AND claimed_at<?",
            (utc(now - timedelta(minutes=5)),),
        )
        rows = db.conn.execute(
            "SELECT * FROM reminders WHERE state='pending' AND due_utc<=?", (utc(now),)
        ).fetchall()
        for r in rows:
            db.conn.execute(
                "UPDATE reminders SET state='claimed',claimed_at=? WHERE id=?",
                (utc(now), r["id"]),
            )
        db.conn.commit()
    except Exception:
        db.conn.rollback()
        raise
    for r in rows:
        try:
            # Missed reminders remain useful after sleep; label them explicitly.
            late = now - datetime.fromisoformat(r["due_utc"]) > timedelta(minutes=5)
            if now - datetime.fromisoformat(r["due_utc"]) > timedelta(minutes=30):
                with db.conn:
                    db.conn.execute("UPDATE reminders SET state='missed' WHERE id=?", (r["id"],))
                continue
            text = ("Пропущенное напоминание: " if late else "") + r["title"]
            if on_notification:
                on_notification(dict(r), text)
            else:
                notify(text)
        except Exception as ex:
            with db.conn:
                db.conn.execute("UPDATE reminders SET state='pending' WHERE id=?", (r["id"],))
                db.conn.execute(
                    "INSERT INTO notification_log(reminder_id,at_utc,result,message) VALUES (?,?,?,?)",
                    (r["id"], utc(now), "error", str(ex)),
                )
        else:
            with db.conn:
                db.conn.execute("UPDATE reminders SET state='sent' WHERE id=?", (r["id"],))
                db.conn.execute(
                    "INSERT INTO notification_log(reminder_id,at_utc,result,message) VALUES (?,?,?,?)",
                    (r["id"], utc(now), "sent", r["title"]),
                )


def main():
    from .database import DB_PATH, Database

    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=str(DB_PATH))
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    from plyer import notification

    db = Database(args.db)

    def notify(text: str) -> None:
        send_notification = notification.notify

        if send_notification is None:
            raise RuntimeError("Системные уведомления недоступны")

        send_notification(
            title="Mue",
            message=text,
            app_name="Mue",
            timeout=15,
        )

    while True:
        sync(db)
        dispatch(db, notify)
        if args.once:
            break
        time.sleep(20)


if __name__ == "__main__":
    main()
