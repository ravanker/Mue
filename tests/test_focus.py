
from day_planner.services.focus import FocusTimer


def test_default_duration():
    timer = FocusTimer()

    assert timer.seconds() == 1500
    assert timer.running is False
    assert timer.progress == 1.0


def test_start():
    timer = FocusTimer()

    timer.start()

    assert timer.running is True
    assert timer.deadline is not None


def test_pause():
    timer = FocusTimer()

    timer.start()
    timer.pause()

    assert timer.running is False
    assert timer.deadline is None


def test_reset():
    timer = FocusTimer()

    timer.start()
    timer.reset(15)

    assert timer.seconds() == 900
    assert timer.running is False


def test_finish():
    timer = FocusTimer()

    timer.finish()

    assert timer.seconds() == 0
    assert timer.running is False
    assert timer.progress == 0


def test_expiration(monkeypatch):
    clock = [100.0]

    monkeypatch.setattr(
        "day_planner.services.focus.time.monotonic",
        lambda: clock[0],
    )

    timer = FocusTimer(1)
    timer.start()

    clock[0] += 60

    assert timer.tick() is True
    assert timer.seconds() == 0
    assert timer.running is False
    assert timer.tick() is False
