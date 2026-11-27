
"""Task filtering and input preparation."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from ..constants import parse_date


def filter_tasks(rows, mode, today):
    result = []

    for row in rows:
        done = bool(row["done"])
        due = row["due_date"]

        matches = (
            mode == "all"
            or (mode == "open" and not done)
            or (mode == "done" and done)
            or (
                mode == "undated"
                and not due
                and not done
            )
            or (
                mode == "today"
                and due == today
                and not done
            )
            or (
                mode == "overdue"
                and bool(due)
                and due < today
                and not done
            )
        )

        if matches:
            result.append(row)

    return result


def prepare_task(
    title,
    due,
    clock,
    priority,
    category,
    repeat,
    parent,
    timezone_name,
):
    task_title = (title or "").strip()

    if not task_title:
        raise ValueError("Введите название")

    ds = parse_date(due or "") if due else None

    if due and not ds:
        raise ValueError("Проверьте дату")

    if repeat and not ds:
        raise ValueError("Для повторения нужен срок")

    at = None

    if clock:
        if not ds:
            raise ValueError(
                "Для напоминания нужна дата"
            )

        t = datetime.strptime(
            clock, "%H:%M"
        ).time()

        at = (
            datetime.combine(
                datetime.fromisoformat(ds).date(),
                t,
                ZoneInfo(timezone_name),
            )
            .astimezone(timezone.utc)
            .isoformat()
        )

    fields = {
        "due_date": ds,
        "due_at": at,
        "priority": int(priority or "0"),
        "category": category,
        "repeat": repeat,
        "parent_id": int(parent) if parent else None,
    }

    return task_title, fields
