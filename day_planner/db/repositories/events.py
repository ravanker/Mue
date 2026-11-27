"""Repository for events."""

import calendar
import json
import sqlite3
from datetime import date, datetime, timedelta

from ...constants import LEGEND
from ...services.recurrence import occurs_on


class EventsRepository:
    def __init__(self, conn: sqlite3.Connection, snapshot):
        self.conn = conn
        self.snapshot = snapshot

    
    @staticmethod
    def _occurs_on(event, target: date) -> bool:
        try:
            start = datetime.strptime(
                event["date"], "%Y-%m-%d"
            ).date()
        except (ValueError, TypeError):
            return False

        repeat = event["recurrence"]

        if not repeat:
            return start == target

        if repeat not in ("daily", "weekly", "monthly"):
            return False

        end = None

        if event["recurrence_end"]:
            try:
                end = datetime.strptime(
                    event["recurrence_end"],
                    "%Y-%m-%d",
                ).date()
            except ValueError:
                pass

        return occurs_on(
            start,
            target,
            repeat,
            end,
        )

    @staticmethod
    def _matches_filters(row, tag_filter, query: str) -> bool:
        if tag_filter is not None and row["tag"] not in tag_filter:
            return False
        if query:
            q = query.lower()
            if (
                q not in (row["title"] or "").lower()
                and q not in (row["tag"] or "").lower()
            ):
                return False
        return True

    def _all_events(self):
        return self.conn.execute(
            "SELECT id, date, time, title, tag, recurrence, recurrence_end, duration, location, description FROM events"
        ).fetchall()

    def get_events_for_month(self, year, month, tag_filter=None):
        """Return set of YYYY-MM-DD strings that have ≥1 matching event."""
        return set(self.get_event_tags_for_month(year, month, tag_filter).keys())

    def add_event(
        self,
        date,
        time,
        title,
        tag,
        recurrence=None,
        recurrence_end=None,
        duration=60,
        location="",
        description="",
    ):
        cur = self.conn.execute(
            "INSERT INTO events(date,time,title,tag,recurrence,recurrence_end,duration,location,description) VALUES (?,?,?,?,?,?,?,?,?)",
            (
                date,
                time,
                title,
                tag,
                recurrence or None,
                recurrence_end or None,
                duration,
                location,
                description,
            ),
        )
        self.conn.commit()
        return cur.lastrowid

    def update_event(
        self,
        event_id,
        date,
        time,
        title,
        tag,
        recurrence=None,
        recurrence_end=None,
        duration=60,
        location="",
        description="",
    ):
        self.snapshot("events", "id=?", (event_id,))
        self.conn.execute(
            "UPDATE events SET date=?,time=?,title=?,tag=?,recurrence=?,recurrence_end=?,duration=?,location=?,description=? WHERE id=?",
            (
                date,
                time,
                title,
                tag,
                recurrence or None,
                recurrence_end or None,
                duration,
                location,
                description,
                event_id,
            ),
        )
        self.conn.commit()

    def event_stats_for_range(self, start_str, end_str):
        counts = {t: 0 for t in LEGEND}
        for ev in self.get_events_in_range(start_str, end_str):
            tag = ev["tag"]
            if tag in counts:
                counts[tag] += 1
        return counts

    def get_events_for_date(self, ds, tag_filter=None, query=""):
        target = date.fromisoformat(ds)
        result = []
        for row in self.conn.execute("SELECT * FROM events WHERE deleted_at IS NULL"):
            base = dict(row)
            exceptions = self.conn.execute(
                "SELECT * FROM event_exceptions WHERE series_id=?", (row["id"],)
            ).fetchall()
            excluded = {r["original_date"] for r in exceptions}
            if self._occurs_on(base, target) and ds not in excluded:
                result.append({**base, "occ_date": ds, "original_date": ds})
            for ex in exceptions:
                if ex["cancelled"]:
                    continue
                merged = {**base, **json.loads(ex["payload"] or "{}")}
                if merged["date"] == ds:
                    result.append(
                        {**merged, "occ_date": ds, "original_date": ex["original_date"]}
                    )
        return sorted(
            [r for r in result if self._matches_filters(r, tag_filter, query)],
            key=lambda r: r["time"],
        )

    def get_events_in_range(self, start_str, end_str, tag_filter=None):
        d = date.fromisoformat(start_str)
        end = date.fromisoformat(end_str)
        rows = []
        while d <= end:
            rows.extend(self.get_events_for_date(d.isoformat(), tag_filter))
            d += timedelta(days=1)
        return rows

    def get_event_tags_for_month(self, year, month, tag_filter=None):
        result = {}
        for day in range(1, calendar.monthrange(year, month)[1] + 1):
            ds = date(year, month, day).isoformat()
            tags = list(
                dict.fromkeys(
                    r["tag"] for r in self.get_events_for_date(ds, tag_filter)
                )
            )
            if tags:
                result[ds] = tags
        return result

    def set_exception(self, sid, original, payload=None, cancelled=False):
        self.snapshot(
            "event_exceptions", "series_id=? AND original_date=?", (sid, original)
        )
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO event_exceptions VALUES (?,?,?,?)",
                (sid, original, json.dumps(payload or {}), int(cancelled)),
            )

    def conflicts(self, ds, clock, duration, exclude=None):
        start = datetime.fromisoformat(ds + "T" + clock)
        end = start + timedelta(minutes=duration)
        rows = self.get_events_in_range(
            (start.date() - timedelta(days=1)).isoformat(), end.date().isoformat()
        )
        return [
            r
            for r in rows
            if (r["id"], r["original_date"]) != exclude
            and datetime.fromisoformat(r["occ_date"] + "T" + r["time"]) < end
            and datetime.fromisoformat(r["occ_date"] + "T" + r["time"])
            + timedelta(minutes=r["duration"])
            > start
        ]
    
    def get_base_date(self, event_id):
        row = self.conn.execute(
            "SELECT date FROM events WHERE id=?",
            (event_id,),
        ).fetchone()

        if row is None:
            raise ValueError("Событие не найдено")

        return row[0]


    def set_reminder(self, event_id, minutes):
        with self.conn:
            self.conn.execute(
                "UPDATE events "
                "SET reminder_minutes=? WHERE id=?",
                (minutes, event_id),
            )


    def resolve_occurrence_date(self, event_id, ds):
        row = self.conn.execute(
            """
            SELECT payload
            FROM event_exceptions
            WHERE series_id=? AND original_date=?
            """,
            (event_id, ds),
        ).fetchone()

        if row:
            return json.loads(row[0]).get("date", ds)

        return ds


    def is_active(self, event_id):
        row = self.conn.execute(
            "SELECT deleted_at FROM events WHERE id=?",
            (event_id,),
        ).fetchone()

        return row is not None and row[0] is None

