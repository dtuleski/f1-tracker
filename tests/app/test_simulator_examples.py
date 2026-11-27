"""Example-based tests for the simulator (US-5)."""

import asyncio
import random
from dataclasses import replace

import pytest
from app_helpers import NOR, PIA, FakeSleep

from race_engine import FakeClock, Origin, SessionType

from app.simulator import MAX_PACE_S, MIN_PACE_S, VARIATION_S, SimulatorSource, auto_paces, next_lap_time

CARS = [replace(NOR, id="nor"), replace(PIA, id="pia")]


def test_keyboard_key_makes_that_car_cross_now():
    clock = FakeClock(start=12.5)
    sim = SimulatorSource(clock)
    events = []
    sim.start(events.append)
    event = sim.key_crossing(2, CARS)
    assert event.tag_id == PIA.tag_id and event.time == 12.5 and event.origin is Origin.SIM
    assert events == [event]


def test_key_for_missing_slot_does_nothing():
    sim = SimulatorSource(FakeClock())
    assert sim.key_crossing(3, CARS) is None


def test_auto_paces_match_the_track():
    rng = random.Random(3)
    for pace in auto_paces(100, rng):
        assert MIN_PACE_S <= pace <= MAX_PACE_S
        assert abs(next_lap_time(pace, rng) - pace) <= VARIATION_S


def test_auto_mode_laps_on_its_own():
    async def scenario():
        clock = FakeClock(start=0.0)
        sim = SimulatorSource(clock, random.Random(2), FakeSleep(clock), mode="auto")
        events = []
        sim.start(events.append)
        sim.session_started(0.0, CARS[:1], SessionType.RACE)
        for _ in range(12):
            await asyncio.sleep(0)
        sim.session_ended()
        return events

    events = asyncio.run(scenario())
    times = [e.time for e in events]
    assert len(times) >= 5
    assert times[0] == pytest.approx(0.3)  # start crossing right after lights out
    for a, b in zip(times[1:], times[2:]):
        assert MIN_PACE_S - VARIATION_S <= b - a <= MAX_PACE_S + VARIATION_S


def test_invalid_mode_is_refused():
    with pytest.raises(ValueError):
        SimulatorSource(FakeClock()).set_mode("warp")
