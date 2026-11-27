"""Shared fixtures for app tests: fake clock and sleep, a service with two cars."""

from __future__ import annotations

import asyncio
import random
from dataclasses import replace
from pathlib import Path

from race_engine import Car, FakeClock, ResultsStore

from app.session_service import SessionService
from app.setup_store import SetupStore
from app.simulator import SimulatorSource

NOR = Car("", 4, "Lando Norris", "NOR", "McLaren", "#FF8000", 4)
PIA = Car("", 81, "Oscar Piastri", "PIA", "McLaren", "#FF8000", 8)


class FakeSleep:
    """Sleeping moves the fake clock forward instead of waiting."""

    def __init__(self, clock: FakeClock) -> None:
        self.clock = clock

    async def __call__(self, seconds: float) -> None:
        self.clock.advance(seconds)
        await asyncio.sleep(0)


def make_service(tmp_path: Path, cars=(NOR, PIA), mode: str = "keyboard", seed: int = 1):
    clock = FakeClock(start=1000.0)
    sleep = FakeSleep(clock)
    store = SetupStore(tmp_path / "data")
    saved = [store.save_car(replace(c, id="")) for c in cars]
    results = ResultsStore(tmp_path / "data" / "results")
    source = SimulatorSource(clock, random.Random(seed), sleep, mode=mode)
    service = SessionService(
        store,
        results,
        tmp_path / "data" / "sessions",
        clock,
        source,
        rng=random.Random(seed),
        sleep=sleep,
        tick_interval=None,
    )
    return service, clock, store, results, saved


def session(service) -> dict:
    return service.state()["session"]


def row(service, code: str) -> dict:
    return next(r for r in session(service)["rows"] if r["code"] == code)
