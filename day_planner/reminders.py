"""One SQLite queue shared by the UI and the optional desktop worker."""

import argparse
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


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
            if (
                h["schedule_kind"] == "quota"
                and db.habit_week_count(h["id"], d) >= h["quota"]
            ):
                continue
            at = datetime.fromisoformat(ds + "T" + h["reminder_time"]).replace(
                tzinfo=zone
            )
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
                db.conn.execute(
                    "UPDATE reminders SET state='cancelled' WHERE id=?", (r["id"],)
                )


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
                    db.conn.execute(
                        "UPDATE reminders SET state='missed' WHERE id=?", (r["id"],)
                    )
                continue
            text = ("Пропущенное напоминание: " if late else "") + r["title"]
            if on_notification:
                on_notification(dict(r), text)
            else:
                notify(text)
        except Exception as ex:
            with db.conn:
                db.conn.execute(
                    "UPDATE reminders SET state='pending' WHERE id=?", (r["id"],)
                )
                db.conn.execute(
                    "INSERT INTO notification_log(reminder_id,at_utc,result,message) VALUES (?,?,?,?)",
                    (r["id"], utc(now), "error", str(ex)),
                )
        else:
            with db.conn:
                db.conn.execute(
                    "UPDATE reminders SET state='sent' WHERE id=?", (r["id"],)
                )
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
            raise RuntimeError(
                "Системные уведомления недоступны"
            )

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
