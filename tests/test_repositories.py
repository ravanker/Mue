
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
