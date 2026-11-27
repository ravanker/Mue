
import pytest

from day_planner.services.tasks import (
    filter_tasks,
    prepare_task,
)

TODAY = "2026-11-27"

TASKS = [
    {
        "id": 1,
        "done": 0,
        "due_date": TODAY,
    },
    {
        "id": 2,
        "done": 0,
        "due_date": "2026-11-26",
    },
    {
        "id": 3,
        "done": 0,
        "due_date": None,
    },
    {
        "id": 4,
        "done": 1,
        "due_date": TODAY,
    },
]


@pytest.mark.parametrize(
    "mode,expected",
    [
        ("all", [1, 2, 3, 4]),
        ("open", [1, 2, 3]),
        ("done", [4]),
        ("today", [1]),
        ("overdue", [2]),
        ("undated", [3]),
    ],
)
def test_filters(mode, expected):
    result = filter_tasks(
        TASKS, mode, TODAY
    )

    assert [
        r["id"] for r in result
    ] == expected


def test_prepare_task():
    title, fields = prepare_task(
        title="  Test task  ",
        due="27.11.2026",
        clock="12:00",
        priority="2",
        category="Work",
        repeat="daily",
        parent=None,
        timezone_name="Asia/Vladivostok",
    )

    assert title == "Test task"
    assert fields["due_date"] == TODAY
    assert fields["priority"] == 2

    assert (
        fields["due_at"]
        == "2026-11-27T02:00:00+00:00"
    )


def test_repeat_without_date():
    with pytest.raises(ValueError):
        prepare_task(
            title="Recurring task",
            due="",
            clock="",
            priority="0",
            category="Personal",
            repeat="daily",
            parent=None,
            timezone_name="Asia/Vladivostok",
        )
