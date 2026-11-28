
from datetime import timedelta
from statistics import median
from time import perf_counter

from day_planner.database import Database


def measure(db, name, action):
    queries = []
    times = []
    counts = []

    db.conn.set_trace_callback(queries.append)

    try:
        for _ in range(10):
            queries.clear()

            start = perf_counter()
            action()

            times.append(
                (perf_counter() - start) * 1000
            )
            counts.append(len(queries))

    finally:
        db.conn.set_trace_callback(None)

    print(
        f"{name:25} "
        f"{median(times):8.2f} ms | "
        f"{median(counts):6.0f} SQL"
    )


db = Database(":memory:")

try:
    today = db.today()

    measure(
        db,
        "Calendar day",
        lambda: db.get_events_for_date(
            today.isoformat()
        ),
    )

    measure(
        db,
        "Calendar month",
        lambda: db.get_event_tags_for_month(
            today.year,
            today.month,
        ),
    )

    measure(
        db,
        "Events 365 days",
        lambda: db.get_events_in_range(
            today.isoformat(),
            (
                today + timedelta(days=364)
            ).isoformat(),
        ),
    )

    measure(db, "Tasks", db.get_todos)
    measure(db, "Notes", db.get_notes)
    measure(db, "Habits", db.get_habits)

finally:
    db.close()
