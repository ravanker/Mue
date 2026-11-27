"""Application runtime state."""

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
class AppState:
    navigation: NavigationState
    calendar: CalendarState
    dashboard: DashboardState
    habits: HabitsState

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
