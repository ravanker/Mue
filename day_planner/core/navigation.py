"""Application screen navigation."""

from ..views import (
    build_calendar,
    build_habits,
    build_notes,
    build_today,
)
from ..views.settings import build_settings


class Navigation:
    SCREENS = (
        build_today,
        build_calendar,
        build_habits,
        build_notes,
        build_settings,
    )

    def __init__(self, app):
        self.app = app

    def switch(self, idx: int) -> None:
        if not 0 <= idx < len(self.SCREENS):
            raise ValueError(f"Unknown screen: {idx}")

        if self.app.state.navigation.tab == idx:
            return

        self.app.state.navigation.tab = idx
        self.app.refresh()

    def content(self):
        builder = self.SCREENS[self.app.state.navigation.tab]
        return builder(self.app)
