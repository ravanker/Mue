from datetime import date
from zoneinfo import ZoneInfo

from day_planner.views.today import completed_by_weekday


def test_completion_counts_use_local_time_and_ignore_incomplete_records():
    rows = [
        {"done": 1, "completed_at": "2026-12-13T16:30:00+00:00"},  # Monday in Vladivostok
        {"done": 1, "completed_at": "2026-12-15T01:00:00+00:00"},
        {"done": 0, "completed_at": "2026-12-15T02:00:00+00:00"},
        {"done": 1, "completed_at": None},
        {"done": 1, "completed_at": "bad date"},
        {"done": 1, "completed_at": "2026-12-01T00:00:00+00:00"},
    ]
    assert completed_by_weekday(rows, date(2026, 12, 15), ZoneInfo("Asia/Vladivostok")) == [
        1,
        1,
        0,
        0,
        0,
        0,
        0,
    ]
