
from datetime import date

from day_planner.services.recurrence import occurs_on


def test_daily():
    assert occurs_on(
        date(2026, 11, 1),
        date(2026, 11, 5),
        "daily",
    )


def test_weekly():
    start = date(2026, 11, 1)

    assert occurs_on(
        start, date(2026, 11, 8), "weekly"
    )

    assert not occurs_on(
        start, date(2026, 11, 9), "weekly"
    )


def test_monthly():
    start = date(2026, 10, 15)

    assert occurs_on(
        start, date(2026, 11, 15), "monthly"
    )

    assert not occurs_on(
        start, date(2026, 11, 16), "monthly"
    )


def test_weekdays():
    start = date(2026, 11, 23)

    assert occurs_on(
        start, date(2026, 11, 27), "weekdays"
    )

    assert not occurs_on(
        start, date(2026, 11, 28), "weekdays"
    )


def test_before_start():
    assert not occurs_on(
        date(2026, 11, 10),
        date(2026, 11, 9),
        "daily",
    )


def test_after_end():
    assert not occurs_on(
        date(2026, 11, 1),
        date(2026, 11, 15),
        "daily",
        date(2026, 11, 10),
    )


def test_single_event():
    start = date(2026, 11, 1)

    assert occurs_on(start, start)

    assert not occurs_on(
        start, date(2026, 11, 2)
    )
