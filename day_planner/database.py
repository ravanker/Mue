from datetime import date
from pathlib import Path

from .db.connection import DB_PATH, connect
from .db.migrations import initialize_schema
from .db.repositories.events import EventsRepository
from .db.repositories.habits import HabitsRepository
from .db.repositories.notes import NotesRepository
from .db.repositories.reminders import RemindersRepository
from .db.repositories.settings import SettingsRepository
from .db.repositories.tasks import TasksRepository
from .db.seed import seed_if_empty
from .db.undo import UndoManager
from .storage import StorageFeatures


class Database(StorageFeatures):
    def __init__(self, path: str | Path = DB_PATH):
        self.path = path
        self.conn = connect(path)

        try:
            initialize_schema(self.conn, self.path)

            self.undo_manager = UndoManager(self.conn)

            self.settings = SettingsRepository(self.conn)
            self.notes = NotesRepository(self.conn)

            self.tasks = TasksRepository(
                self.conn,
                self.today,
                self.get_setting,
            )

            self.events = EventsRepository(
                self.conn,
                self.snapshot,
            )

            self.habits = HabitsRepository(
                self.conn,
                self.today,
            )
            self.reminders = RemindersRepository(self.conn)

            seed_if_empty(self)
            self.ensure_task_occurrences()

        except Exception:
            self.conn.close()
            raise



    # ── settings ────────────────────────────────

    def get_setting(self, key, default=None):
        return self.settings.get(key, default)

    def set_setting(self, key, value):
        self.settings.set(key, value)

    # ── todos ───────────────────────────────────
    def get_todos(self):
        return self.tasks.get_todos()

    def todo_stats(self):
        return self.tasks.todo_stats()

    # ── events helpers ──────────────────────────
    @staticmethod
    def _occurs_on(event, target: date) -> bool:
        return EventsRepository._occurs_on(event, target)

    @staticmethod
    def _matches_filters(row, tag_filter, query: str) -> bool:
        return EventsRepository._matches_filters(row, tag_filter, query)

    def _all_events(self):
        return self.events._all_events()

    def get_events_for_month(self, year, month, tag_filter=None):
        return self.events.get_events_for_month(year, month, tag_filter)

    def add_event(self, date, time, title, tag, recurrence=None, recurrence_end=None, duration=60, location='', description=''):
        return self.events.add_event(date, time, title, tag, recurrence, recurrence_end, duration, location, description)

    def update_event(self, event_id, date, time, title, tag, recurrence=None, recurrence_end=None, duration=60, location='', description=''):
        return self.events.update_event(event_id, date, time, title, tag, recurrence, recurrence_end, duration, location, description)

    def event_stats_for_range(self, start_str, end_str):
        return self.events.event_stats_for_range(start_str, end_str)

    # ── notes ───────────────────────────────────

    def get_notes(self, query=""):
        return self.notes.get_all(query)

    def get_note(self, note_id):
        return self.notes.get(note_id)

    def add_note(self, title="New note", content=""):
        return self.notes.add(title, content)

    def update_note(self, note_id, title, content):
        self.notes.update(note_id, title, content)

    # ── habits ──────────────────────────────────
    def get_habits(self, include_archived=False):
        return self.habits.get_habits(include_archived)

    def add_habit(self, title, color='#60A5FA'):
        return self.habits.add_habit(title, color)

    def update_habit(self, habit_id, title, color):
        return self.habits.update_habit(habit_id, title, color)

    def get_habit_completion_rate(self, habit_id, days=30):
        return self.habits.get_habit_completion_rate(habit_id, days)

    def close(self):
        self.conn.close()

    def add_todo(self, text, **fields):
        return self.tasks.add_todo(text, **fields)

    def update_todo(self, tid, text, **fields):
        return self.tasks.update_todo(tid, text, **fields)

    def toggle_todo(self, tid, done):
        return self.tasks.toggle_todo(tid, done)

    def save_task_template(self, tid):
        return self.tasks.save_task_template(tid)

    def ensure_task_occurrences(self, start=None, end=None):
        return self.tasks.ensure_task_occurrences(start, end)

    def get_events_for_date(self, ds, tag_filter=None, query=''):
        return self.events.get_events_for_date(ds, tag_filter, query)

    def get_events_in_range(self, start_str, end_str, tag_filter=None):
        return self.events.get_events_in_range(start_str, end_str, tag_filter)

    def get_event_tags_for_month(self, year, month, tag_filter=None):
        return self.events.get_event_tags_for_month(year, month, tag_filter)

    def set_exception(self, sid, original, payload=None, cancelled=False):
        return self.events.set_exception(sid, original, payload, cancelled)

    def conflicts(self, ds, clock, duration, exclude=None):
        return self.events.conflicts(ds, clock, duration, exclude)

    def configure_habit(self, hid, **fields):
        return self.habits.configure_habit(hid, **fields)

    def habit_config(self, hid, ds):
        return self.habits.habit_config(hid, ds)

    def habit_due(self, hid, ds):
        return self.habits.habit_due(hid, ds)

    def set_habit_value(self, hid, ds, value):
        return self.habits.set_habit_value(hid, ds, value)

    def is_habit_done(self, hid, ds):
        return self.habits.is_habit_done(hid, ds)

    def toggle_habit(self, hid, ds):
        return self.habits.toggle_habit(hid, ds)

    def get_habit_logs_for_range(self, start, end):
        return self.habits.get_habit_logs_for_range(start, end)

    def get_habit_streak(self, hid, up_to=None):
        return self.habits.get_habit_streak(hid, up_to)

    def habit_week_count(self, hid, day=None):
        return self.habits.habit_week_count(hid, day)

    def get_event_base_date(self, event_id):
        return self.events.get_base_date(event_id)


    def set_event_reminder(self, event_id, minutes):
        self.events.set_reminder(event_id, minutes)


    def resolve_event_date(self, event_id, ds):
        return self.events.resolve_occurrence_date(
            event_id, ds
        )


    def is_event_active(self, event_id):
        return self.events.is_active(event_id)


    def get_habit_log(self, hid, ds):
        return self.habits.get_log(hid, ds)


    def get_missed_reminders(self, limit=50):
        return self.reminders.get_missed(limit)
