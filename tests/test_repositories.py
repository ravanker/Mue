from datetime import timedelta

import pytest

from day_planner.database import Database


@pytest.fixture
def db():
    database = Database(":memory:")

    try:
        yield database
    finally:
        database.close()


def test_setting_default(db):
    assert db.get_setting(
        "unknown_setting", "default"
    ) == "default"


def test_setting_save(db):
    db.set_setting("theme", "dark")

    assert db.get_setting("theme") == "dark"


def test_setting_update(db):
    db.set_setting("theme", "dark")
    db.set_setting("theme", "light")

    assert db.get_setting("theme") == "light"


def test_note_create(db):
    note_id = db.add_note(
        "Test note", "Test content"
    )

    note = db.get_note(note_id)

    assert note is not None
    assert note["title"] == "Test note"
    assert note["content"] == "Test content"


def test_note_update(db):
    note_id = db.add_note("Old title", "Old content")

    db.update_note(
        note_id, "New title", "New content"
    )

    note = db.get_note(note_id)

    assert note["title"] == "New title"
    assert note["content"] == "New content"


def test_note_search(db):
    note_id = db.add_note(
        "Unique test title",
        "Unique test content",
    )

    notes = db.get_notes("Unique test")

    assert any(
        note["id"] == note_id
        for note in notes
    )


def test_note_delete_and_undo(db):
    note_id = db.add_note("Undo test")

    db.delete_note(note_id)

    assert db.get_note(note_id) is None

    assert db.undo_delete() is True
    assert db.get_note(note_id) is not None

def test_task_create(db):
    tid = db.add_todo("Test task")

    task = next(
        row for row in db.get_todos()
        if row["id"] == tid
    )

    assert task["text"] == "Test task"
    assert task["done"] == 0


def test_task_update(db):
    tid = db.add_todo("Old task")

    db.update_todo(
        tid,
        "Updated task",
        priority=2,
    )

    task = next(
        row for row in db.get_todos()
        if row["id"] == tid
    )

    assert task["text"] == "Updated task"
    assert task["priority"] == 2


def test_task_completion(db):
    tid = db.add_todo("Complete task")

    db.toggle_todo(tid, True)

    task = next(
        row for row in db.get_todos()
        if row["id"] == tid
    )

    assert task["done"] == 1
    assert task["completed_at"] is not None


def test_task_subtasks(db):
    parent = db.add_todo("Parent task")

    child = db.add_todo(
        "Child task",
        parent_id=parent,
    )

    db.toggle_todo(parent, True)

    tasks = {
        row["id"]: row
        for row in db.get_todos()
    }

    assert tasks[parent]["done"] == 1
    assert tasks[child]["done"] == 1


def test_recurring_task(db):
    today = db.today()

    db.add_todo(
        "Daily test",
        due_date=today.isoformat(),
        repeat="daily",
    )

    tasks = [
        row for row in db.get_todos()
        if row["text"] == "Daily test"
    ]

    assert len(tasks) == 15

    db.ensure_task_occurrences()

    tasks = [
        row for row in db.get_todos()
        if row["text"] == "Daily test"
    ]

    assert len(tasks) == 15


def test_task_delete_and_undo(db):
    tid = db.add_todo("Delete task")

    db.delete_todo(tid)

    assert not any(
        row["id"] == tid
        for row in db.get_todos()
    )

    assert db.undo_delete() is True

    assert any(
        row["id"] == tid
        for row in db.get_todos()
    )

def test_event_create(db):
    day = (
        db.today() + timedelta(days=100)
    ).isoformat()

    eid = db.add_event(
        day,
        "12:00",
        "Test event",
        "Work",
    )

    events = db.get_events_for_date(day)

    assert any(
        event["id"] == eid
        for event in events
    )


def test_event_update_and_undo(db):
    day = (
        db.today() + timedelta(days=100)
    ).isoformat()

    eid = db.add_event(
        day, "12:00", "Old event", "Work"
    )

    db.update_event(
        eid, day, "13:00", "New event", "Work"
    )

    event = next(
        row for row in db.get_events_for_date(day)
        if row["id"] == eid
    )

    assert event["title"] == "New event"

    assert db.undo_delete() is True

    event = next(
        row for row in db.get_events_for_date(day)
        if row["id"] == eid
    )

    assert event["title"] == "Old event"
    assert event["time"] == "12:00"


def test_event_recurrence(db):
    start = db.today() + timedelta(days=100)

    eid = db.add_event(
        start.isoformat(),
        "10:00",
        "Daily event",
        "Work",
        recurrence="daily",
    )

    tomorrow = (
        start + timedelta(days=1)
    ).isoformat()

    assert any(
        row["id"] == eid
        for row in db.get_events_for_date(tomorrow)
    )


def test_event_exception(db):
    start = db.today() + timedelta(days=100)

    eid = db.add_event(
        start.isoformat(),
        "10:00",
        "Daily exception test",
        "Work",
        recurrence="daily",
    )

    day = (
        start + timedelta(days=1)
    ).isoformat()

    db.set_exception(
        eid,
        day,
        cancelled=True,
    )

    assert not any(
        row["id"] == eid
        for row in db.get_events_for_date(day)
    )

    assert db.undo_delete() is True

    assert any(
        row["id"] == eid
        for row in db.get_events_for_date(day)
    )


def test_event_conflict(db):
    day = (
        db.today() + timedelta(days=100)
    ).isoformat()

    eid = db.add_event(
        day,
        "12:00",
        "Conflict test",
        "Work",
        duration=60,
    )

    conflicts = db.conflicts(
        day, "12:30", 30
    )

    assert any(
        row["id"] == eid
        for row in conflicts
    )

def test_habit_create(db):
    hid = db.add_habit(
        "Test habit",
        "#60A5FA",
    )

    habits = db.get_habits()

    assert any(
        row["id"] == hid
        for row in habits
    )


def test_habit_update(db):
    hid = db.add_habit("Old habit")

    db.update_habit(
        hid,
        "New habit",
        "#FF0000",
    )

    habit = next(
        row for row in db.get_habits()
        if row["id"] == hid
    )

    assert habit["title"] == "New habit"
    assert habit["color"] == "#FF0000"


def test_habit_completion(db):
    hid = db.add_habit("Daily habit")
    today = db.today().isoformat()

    assert not db.is_habit_done(hid, today)

    db.toggle_habit(hid, today)

    assert db.is_habit_done(hid, today)

    db.toggle_habit(hid, today)

    assert not db.is_habit_done(hid, today)


def test_habit_target(db):
    hid = db.add_habit("Water")
    today = db.today().isoformat()

    db.configure_habit(
        hid,
        target=5,
        unit="cups",
    )

    db.set_habit_value(hid, today, 3)

    assert not db.is_habit_done(hid, today)

    db.set_habit_value(hid, today, 5)

    assert db.is_habit_done(hid, today)


def test_habit_delete_and_undo(db):
    hid = db.add_habit("Delete habit")

    db.delete_habit(hid)

    assert not any(
        row["id"] == hid
        for row in db.get_habits()
    )

    assert db.undo_delete() is True

    assert any(
        row["id"] == hid
        for row in db.get_habits()
    )

def test_event_reminder(db):
    ds = db.today().isoformat()

    eid = db.add_event(
        ds, "12:00", "Reminder test", "Work"
    )

    db.set_event_reminder(eid, 15)

    event = next(
        r for r in db.get_events_for_date(ds)
        if r["id"] == eid
    )

    assert event["reminder_minutes"] == 15


def test_event_base_date(db):
    ds = db.today().isoformat()

    eid = db.add_event(
        ds, "10:00", "Base date", "Work"
    )

    assert db.get_event_base_date(eid) == ds


def test_resolve_event_date(db):
    start = db.today()
    ds = start.isoformat()

    moved = (
        start + timedelta(days=1)
    ).isoformat()

    eid = db.add_event(
        ds, "10:00", "Moved event", "Work"
    )

    db.set_exception(
        eid, ds, {"date": moved}
    )

    assert db.resolve_event_date(eid, ds) == moved


def test_habit_log(db):
    hid = db.add_habit("Habit log")
    ds = db.today().isoformat()

    db.set_habit_value(hid, ds, 1)

    log = db.get_habit_log(hid, ds)

    assert log is not None
    assert log["value"] == 1


def test_event_active(db):
    eid = db.add_event(
        db.today().isoformat(),
        "12:00",
        "Active event",
        "Work",
    )

    assert db.is_event_active(eid)

    db.delete_event(eid)

    assert not db.is_event_active(eid)

    db.undo_delete()

    assert db.is_event_active(eid)


def test_empty_undo(db):
    assert db.undo_delete() is False


def test_missed_reminders(db):
    with db.conn:
        db.conn.execute(
            """
            INSERT INTO reminders(
                entity, entity_id, occurrence,
                due_utc, title, state
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "event",
                1,
                "2026-11-27",
                "2026-11-27T10:00:00+00:00",
                "Missed event",
                "missed",
            ),
        )

    rows = db.get_missed_reminders()

    assert len(rows) == 1
    assert rows[0]["title"] == "Missed event"
