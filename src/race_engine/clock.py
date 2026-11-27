"""Shared time base (component C4).

Camera frame times, simulator events and start lights all use ``now()`` so
lap times are consistent whatever the crossing source.
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Protocol


class Clock(Protocol):
    def now(self) -> float:
        """Monotonic seconds."""

    def wall_time(self) -> datetime:
        """Local date and time, only for results files."""


class SystemClock:
    def now(self) -> float:
        return time.monotonic()

    def wall_time(self) -> datetime:
        return datetime.now().astimezone()


class FakeClock:
    """Clock for tests: time only moves when told to."""

    def __init__(self, start: float = 0.0, wall: datetime | None = None) -> None:
        self._now = start
        self._wall = wall or datetime(2026, 1, 1, 12, 0, 0).astimezone()

    def now(self) -> float:
        return self._now

    def wall_time(self) -> datetime:
        return self._wall

    def advance(self, seconds: float) -> float:
        self._now += seconds
        return self._now

    def set(self, value: float) -> None:
        self._now = value
