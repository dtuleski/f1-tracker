"""Simulator crossing source (component C3b, FR-15, US-5).

- Keyboard mode: a key per car slot records a crossing now.
- Auto mode: each car laps at its own base pace (10 to 15 s, the real track)
  with up to 0.4 s of variation per lap. Auto cars never jump the start.
"""

from __future__ import annotations

import asyncio
import random
from typing import Awaitable, Callable, Optional, Sequence

from race_engine import Car, Clock, CrossingEvent, Origin, SessionType

from .crossing_source import CrossingHandler, SourceStatus

KEYBOARD = "keyboard"
AUTO = "auto"
MODES = (KEYBOARD, AUTO)

MIN_PACE_S = 10.0
MAX_PACE_S = 15.0
VARIATION_S = 0.4

Sleep = Callable[[float], Awaitable[None]]


def auto_paces(count: int, rng: random.Random) -> list[float]:
    """A base lap time per car, between 10 and 15 s."""
    return [rng.uniform(MIN_PACE_S, MAX_PACE_S) for _ in range(count)]


def next_lap_time(base: float, rng: random.Random) -> float:
    return base + rng.uniform(-VARIATION_S, VARIATION_S)


class SimulatorSource:
    kind = "sim"

    def __init__(
        self,
        clock: Clock,
        rng: Optional[random.Random] = None,
        sleep: Sleep = asyncio.sleep,
        mode: str = KEYBOARD,
    ) -> None:
        self._clock = clock
        self._rng = rng or random.Random()
        self._sleep = sleep
        self._mode = mode
        self._handler: Optional[CrossingHandler] = None
        self._cars: list[Car] = []
        self._session_type: Optional[SessionType] = None
        self._tasks: list[asyncio.Task] = []
        self._paces: dict[str, float] = {}

    # ----- CrossingSource -------------------------------------------------

    def start(self, on_crossing: CrossingHandler) -> None:
        self._handler = on_crossing

    def stop(self) -> None:
        self._cancel_tasks()
        self._handler = None

    def status(self) -> SourceStatus:
        return SourceStatus(
            kind=self.kind,
            running=self._handler is not None,
            detail={"mode": self._mode, "auto_cars": len(self._tasks), "paces": dict(self._paces)},
        )

    def session_started(self, time: float, cars: Sequence[Car], session_type: SessionType) -> None:
        self._cars = list(cars)
        self._session_type = session_type
        if self._mode == AUTO:
            self._start_auto()

    def session_ended(self) -> None:
        self._cancel_tasks()
        self._cars = []
        self._session_type = None

    # ----- simulator controls --------------------------------------------

    @property
    def mode(self) -> str:
        return self._mode

    def set_mode(self, mode: str) -> None:
        if mode not in MODES:
            raise ValueError(f"Simulation mode must be one of {', '.join(MODES)}.")
        if mode == self._mode:
            return
        self._mode = mode
        if mode == AUTO and self._cars:
            self._start_auto()
        if mode == KEYBOARD:
            self._cancel_tasks()

    def key_crossing(self, slot: int, cars: Optional[Sequence[Car]] = None) -> Optional[CrossingEvent]:
        """Keyboard mode: the car in ``slot`` (1 to 4) crosses the line now."""
        pool = list(cars) if cars is not None else self._cars
        if not (1 <= slot <= len(pool)):
            return None
        return self._emit(pool[slot - 1])

    # ----- internals ------------------------------------------------------

    def _emit(self, car: Car) -> Optional[CrossingEvent]:
        event = CrossingEvent(tag_id=car.tag_id, time=self._clock.now(), origin=Origin.SIM)
        if self._handler is not None:
            self._handler(event)
        return event

    def _start_auto(self) -> None:
        self._cancel_tasks()
        loop = asyncio.get_running_loop()
        paces = auto_paces(len(self._cars), self._rng)
        self._paces = {car.id: pace for car, pace in zip(self._cars, paces)}
        for i, (car, pace) in enumerate(zip(self._cars, paces)):
            if self._session_type is SessionType.RACE:
                first = 0.3 + 0.15 * i  # start crossing right after lights out
            else:
                first = self._rng.uniform(2.0, 6.0)  # out lap in qualifying
            self._tasks.append(loop.create_task(self._auto_car(car, pace, first)))

    async def _auto_car(self, car: Car, pace: float, first: float) -> None:
        await self._sleep(first)
        self._emit(car)
        while True:
            await self._sleep(next_lap_time(pace, self._rng))
            self._emit(car)

    def _cancel_tasks(self) -> None:
        for task in self._tasks:
            task.cancel()
        self._tasks = []
        self._paces = {}
