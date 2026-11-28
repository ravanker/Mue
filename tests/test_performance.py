
from datetime import timedelta

from day_planner.database import Database


def test_calendar_query_count():
    db = Database(":memory:")
    queries = []

    try:
        db.conn.set_trace_callback(
            queries.append
        )

        today = db.today()
        queries.clear()

        db.get_event_tags_for_month(
            today.year,
            today.month,
        )

        assert len(queries) <= 2

    finally:
        db.conn.set_trace_callback(None)
        db.close()


def test_range_query_count():
    db = Database(":memory:")
    queries = []

    try:
        today = db.today()

        db.conn.set_trace_callback(
            queries.append
        )

        db.get_events_in_range(
            today.isoformat(),
            (
                today + timedelta(days=364)
            ).isoformat(),
        )

        assert len(queries) <= 2

    finally:
        db.conn.set_trace_callback(None)
        db.close()


def test_range_matches_daily_results():
    db = Database(":memory:")

    try:
        start = db.today()
        end = start + timedelta(days=7)

        event_id = db.add_event(
            start.isoformat(),
            "12:00",
            "Recurring performance test",
            "Work",
            recurrence="daily",
        )

        db.set_exception(
            event_id,
            (start + timedelta(days=1)).isoformat(),
            cancelled=True,
        )

        db.set_exception(
            event_id,
            (start + timedelta(days=2)).isoformat(),
            {
                "date": (
                    start + timedelta(days=4)
                ).isoformat()
            },
        )

        expected = []

        current = start

        while current <= end:
            expected.extend(
                db.get_events_for_date(
                    current.isoformat()
                )
            )

            current += timedelta(days=1)

        actual = db.get_events_in_range(
            start.isoformat(),
            end.isoformat(),
        )

        assert actual == expected

    finally:
        db.close()
