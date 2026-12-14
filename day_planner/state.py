"""Application state and validated persisted preferences."""

import math
from dataclasses import dataclass, field
from datetime import date


@dataclass
class NavigationState:
    tab: int = 0
    sidebar_open: bool = False
    editing_text: bool = False


@dataclass
class CalendarState:
    month: date
    selected_day: str
    mode: str = "month"

    active_tags: set[str] = field(default_factory=set)
    event_query: str = ""


@dataclass
class DashboardState:
    editing: bool = False
    page: int = 0
    widget_pages: dict[str, int] = field(default_factory=dict)
    todo_filter: str = "open"


@dataclass
class HabitsState:
    month: date


@dataclass
class NotesState:
    current_id: int | None = None
    search: str = ""
    scroll: float = 0.0
    drafts: dict = field(default_factory=dict)


@dataclass
class ProfileState:
    draft: dict | None = None


@dataclass
class VoiceState:
    feedback: str = ""
    event_draft: dict = field(default_factory=dict)
    event_time: str | None = None


@dataclass
class SessionState:
    alive: bool = True


@dataclass
class AppState:
    navigation: NavigationState
    calendar: CalendarState
    dashboard: DashboardState
    habits: HabitsState
    notes: NotesState = field(default_factory=NotesState)
    profile: ProfileState = field(default_factory=ProfileState)
    voice: VoiceState = field(default_factory=VoiceState)
    session: SessionState = field(default_factory=SessionState)

    @classmethod
    def create(
        cls,
        today: date,
        calendar_mode: str = "month",
    ) -> "AppState":

        return cls(
            navigation=NavigationState(),
            calendar=CalendarState(
                month=today.replace(day=1),
                selected_day=today.isoformat(),
                mode=calendar_mode,
            ),
            dashboard=DashboardState(),
            habits=HabitsState(
                month=today.replace(day=1),
            ),
        )


class AppSettings:
    def __init__(self, db):
        self.db = db
        self.reload()

    def reload(self):
        self.theme = self.get("theme", "dark")
        self.lang = self.get("lang", "ru")

        self.text_scale = self.get_float("text_scale", 1.0, 1.0, 1.3)

        self.neon = self.get_float("neon", 0.7, 0.0, 1.0)

        self.reduced_motion = self.get_bool("reduced_motion", False)

    def get(self, key: str, default: str = "") -> str:
        value = self.db.get_setting(key, default)

        return str(value) if value is not None else default

    def set(self, key: str, value):
        self.db.set_setting(key, str(value))
        self.reload()

    def get_bool(
        self,
        key: str,
        default: bool = False,
    ) -> bool:

        value = self.get(
            key,
            "1" if default else "0",
        )

        return value == "1"

    def get_float(
        self,
        key: str,
        default: float,
        minimum: float,
        maximum: float,
    ) -> float:

        try:
            value = float(self.get(key, str(default)))
        except (ValueError, TypeError):
            return default

        if not math.isfinite(value):
            return default

        return max(
            minimum,
            min(maximum, value),
        )
