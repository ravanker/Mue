from datetime import date

from day_planner.core.state import AppState


def test_initial_state():
    state = AppState.create(date(2026, 11, 27))

    assert state.navigation.tab == 0
    assert state.navigation.sidebar_open is False
    assert state.calendar.month == date(2026, 11, 1)
    assert state.calendar.selected_day == "2026-11-27"
    assert state.calendar.mode == "month"
    assert state.dashboard.todo_filter == "open"
    assert state.habits.month == date(2026, 11, 1)


def test_calendar_mode():
    state = AppState.create(
        date(2026, 11, 27),
        calendar_mode="week",
    )

    assert state.calendar.mode == "week"


def test_independent_states():
    first = AppState.create(date.today())
    second = AppState.create(date.today())

    first.calendar.active_tags.add("Work")
    first.dashboard.widget_pages["tasks"] = 2

    assert not second.calendar.active_tags
    assert not second.dashboard.widget_pages


def test_navigation_state():
    state = AppState.create(date.today())

    state.navigation.tab = 3
    state.navigation.sidebar_open = True

    assert state.navigation.tab == 3
    assert state.navigation.sidebar_open is True


def test_dashboard_state():
    state = AppState.create(date.today())

    state.dashboard.editing = True
    state.dashboard.page = 2
    state.dashboard.todo_filter = "done"

    assert state.dashboard.editing is True
    assert state.dashboard.page == 2
    assert state.dashboard.todo_filter == "done"

def test_notes_state():
    state = AppState.create(date.today())

    state.notes.current_id = 5
    state.notes.search = "Meeting"

    assert state.notes.current_id == 5
    assert state.notes.search == "Meeting"


def test_voice_state():
    state = AppState.create(date.today())

    state.voice.event_draft["title"] = "Meeting"
    state.voice.event_time = "12:00"

    assert state.voice.event_draft["title"] == "Meeting"
    assert state.voice.event_time == "12:00"


def test_independent_drafts():
    first = AppState.create(date.today())
    second = AppState.create(date.today())

    first.voice.event_draft["title"] = "Meeting"
    first.notes.drafts[1] = "Note"

    assert not second.voice.event_draft
    assert not second.notes.drafts


def test_session_state():
    state = AppState.create(date.today())

    assert state.session.alive is True

    state.session.alive = False

    assert state.session.alive is False
