
"""Independent focus timer service."""

import math
import time


class FocusTimer:
    def __init__(self, minutes: int = 25):
        self.duration = minutes * 60
        self.remaining = self.duration
        self.deadline: float | None = None
        self.running = False

    def seconds(self) -> int:
        if self.running and self.deadline is not None:
            return max(
                0,
                math.ceil(self.deadline - time.monotonic()),
            )

        return self.remaining

    def start(self) -> None:
        if self.running:
            return

        if self.remaining <= 0:
            self.remaining = self.duration

        self.deadline = time.monotonic() + self.remaining
        self.running = True

    def pause(self) -> None:
        if not self.running:
            return

        self.remaining = self.seconds()
        self.running = False
        self.deadline = None

    def toggle(self) -> None:
        if self.running:
            self.pause()
        else:
            self.start()

    def reset(self, minutes: int | None = None) -> None:
        if minutes is not None:
            if minutes <= 0:
                raise ValueError("Duration must be positive")

            self.duration = minutes * 60

        self.running = False
        self.deadline = None
        self.remaining = self.duration

    def finish(self) -> None:
        self.running = False
        self.remaining = 0
        self.deadline = None

    def tick(self) -> bool:
        if self.running and self.seconds() <= 0:
            self.finish()
            return True

        return False

    @property
    def progress(self) -> float:
        return self.seconds() / self.duration
