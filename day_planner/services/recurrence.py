
"""Shared recurrence rules."""

import calendar
from datetime import date, timedelta


def occurs_on(
    start: date,
    target: date,
    repeat: str | None = None,
    end: date | None = None,
) -> bool:

    if target < start:
        return False

    if end is not None and target > end:
        return False

    if not repeat:
        return target == start

    delta = (target - start).days

    if repeat == "daily":
        return True

    if repeat == "weekly":
        return delta % 7 == 0

    if repeat == "monthly":
        return target.day == start.day

    if repeat == "weekdays":
        return target.weekday() < 5

    return False


def next_date(value, repeat):
    d = date.fromisoformat(value)

    if repeat == "daily":
        return (d + timedelta(days=1)).isoformat()

    if repeat == "weekly":
        return (d + timedelta(days=7)).isoformat()

    y, m = (
        (d.year + 1, 1)
        if d.month == 12
        else (d.year, d.month + 1)
    )

    return date(
        y,
        m,
        min(d.day, calendar.monthrange(y, m)[1]),
    ).isoformat()
