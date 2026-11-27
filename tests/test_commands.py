
import pytest

from day_planner.database import Database
from day_planner.services.commands import CommandService


@pytest.fixture
def commands():
    db = Database(":memory:")
    focus_calls = []

    service = CommandService(
        db,
        focus_calls.append,
    )

    try:
        yield service, db, focus_calls
    finally:
        db.close()


def test_navigation(commands):
    service, _, _ = commands

    result = service.process("Открой календарь")

    assert result.tab == 1


def test_task_confirmation(commands):
    service, db, _ = commands

    result = service.process(
        "Добавь задачу Проверка команд"
    )

    assert result.confirmation
    assert result.action is not None

    assert not any(
        r["text"] == "Проверка команд"
        for r in db.get_todos()
    )

    result.action()

    assert any(
        r["text"] == "Проверка команд"
        for r in db.get_todos()
    )


def test_focus(commands):
    service, _, calls = commands

    result = service.process("Фокус на 45 минут")

    assert calls == []
    assert result.action is not None

    result.action()

    assert calls == [45]


def test_event_draft(commands):
    service, db, _ = commands

    result = service.process(
        "Добавь событие тренировка завтра в 18:30"
    )

    assert result.open_event
    assert result.event_draft is not None
    assert result.event_draft["title"] == "тренировка"
    assert result.event_draft["time"] == "18:30"
    assert result.event_draft["tag"] == "Health"


def test_move_event(commands):
    service, db, _ = commands

    eid = db.add_event(
        db.today().isoformat(),
        "12:00",
        "Уникальная встреча",
        "Work",
    )

    result = service.process(
        "Перенеси Уникальная встреча завтра в 15:00"
    )

    assert result.open_event
    assert result.event_row is not None
    assert result.event_row["id"] == eid
    assert result.event_row["time"] == "15:00"


def test_move_deleted_event(commands):
    service, db, _ = commands

    eid = db.add_event(
        db.today().isoformat(),
        "12:00",
        "Удаленная встреча",
        "Work",
    )

    db.delete_event(eid)

    result = service.process(
        "Перенеси Удаленная встреча завтра в 15:00"
    )

    assert not result.open_event
    assert "0" in result.message


def test_complete_task(commands):
    service, db, _ = commands

    tid = db.add_todo("Уникальная проверка")

    result = service.process(
        "Заверши Уникальная проверка"
    )

    assert result.action is not None

    result.action()

    task = next(
        r for r in db.get_todos()
        if r["id"] == tid
    )

    assert task["done"] == 1


def test_missing_event_details(commands):
    service, _, _ = commands

    result = service.process(
        "Добавь событие встреча"
    )

    assert not result.open_event
    assert "Уточните" in result.message
