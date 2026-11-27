"""Shared Hypothesis generators for race engine property tests (PBT-07).

Times are generated in tenths of a millisecond and made unique per car, so
no two crossings share a time. Lap times are drawn around the 10-15 s laps of
the real track (Unit 1 plan Q1 C).
"""

from __future__ import annotations

import string
from dataclasses import dataclass, field
from typing import Optional

from hypothesis import strategies as st

from race_engine import Car, EngineError, Origin, QualifyingSettings, RaceEngine, RaceSettings

TICKS = 10_000  # time units per second

TEAMS = [("McLaren", "#FF8000"), ("Red Bull", "#3671C6"), ("Ferrari", "#E8002D"), ("Mercedes", "#27F4D2")]


@st.composite
def car_lists(draw, min_size: int = 1, max_size: int = 4, max_tag: int = 586) -> list[Car]:
    n = draw(st.integers(min_size, max_size))
    numbers = draw(st.lists(st.integers(1, 99), min_size=n, max_size=n, unique=True))
    tags = draw(st.lists(st.integers(0, max_tag), min_size=n, max_size=n, unique=True))
    codes = draw(
        st.lists(st.text(alphabet=string.ascii_uppercase, min_size=3, max_size=3), min_size=n, max_size=n)
    )
    cars = []
    for i in range(n):
        team, color = draw(st.sampled_from(TEAMS))
        cars.append(Car(f"car{i}", numbers[i], f"Driver {codes[i]}", codes[i], team, color, tags[i]))
    return cars


@dataclass
class Scenario:
    """A session to replay through the engine: settings plus timed actions."""

    cars: list[Car]
    settings: object
    actions: list[tuple[str, Optional[str], float]] = field(default_factory=list)
    lights_out: Optional[float] = None
    start: Optional[float] = None

    def sorted_actions(self) -> list[tuple[str, Optional[str], float]]:
        return sorted(self.actions, key=lambda a: a[2])

    @property
    def last_time(self) -> float:
        return max(a[2] for a in self.actions)


def _t(ticks: int, car_index: int = 0) -> float:
    # Unique per car: the last digit of the tick count is the car index.
    return (ticks * 10 + car_index) / (TICKS * 10)


@st.composite
def race_scenarios(
    draw,
    corrections: bool = True,
    dnf: bool = True,
    end: bool = True,
    finish: bool = True,
    min_cars: int = 1,
) -> Scenario:
    cars = draw(car_lists(min_size=min_cars))
    ids = [c.id for c in cars]
    grid = draw(st.permutations(ids))
    laps = draw(st.integers(1, 12)) if finish else draw(st.integers(4, 12))
    settings = RaceSettings(
        car_ids=tuple(ids),
        grid_order=tuple(grid),
        laps=laps,
        jump_start_penalty_s=float(draw(st.integers(0, 10))),
        min_lap_time_s=draw(st.integers(30, 80)) / 10,
    )
    t0 = draw(st.integers(0, 1_000_000 * TICKS // 1000))
    hold = draw(st.integers(2 * TICKS // 10, 3 * TICKS))
    t1 = t0 + 4 * TICKS + hold
    actions: list[tuple[str, Optional[str], float]] = [("sequence", None, _t(t0)), ("lights_out", None, _t(t1))]
    end_ticks = t1

    for i, car_id in enumerate(ids):
        if draw(st.integers(0, 7)) == 0:
            actions.append(("cross", car_id, _t(draw(st.integers(t0 + 1, t1 - 1)), i)))  # jump start
            if draw(st.booleans()):
                actions.append(("cross", car_id, _t(draw(st.integers(t0 + 1, t1 - 1)), i)))
        else:
            actions.append(("cross", car_id, _t(t1 + draw(st.integers(TICKS // 20, 3 * TICKS // 2)), i)))
        n_laps = draw(st.integers(0, laps + 2)) if finish else draw(st.integers(0, laps - 2))
        t = t1
        for _ in range(n_laps):
            t += draw(st.integers(9 * TICKS, 16 * TICKS))
            if draw(st.integers(0, 15)) != 0:  # sometimes the camera misses it
                actions.append(("cross", car_id, _t(t, i)))
            if draw(st.integers(0, 15)) == 0:  # sometimes it sees the car twice
                actions.append(("cross", car_id, _t(t + draw(st.integers(1, 2 * TICKS)), i)))
        end_ticks = max(end_ticks, t)

    if corrections:
        for _ in range(draw(st.integers(0, 3))):
            kind = draw(st.sampled_from(["add", "remove"]))
            car_id = draw(st.sampled_from(ids))
            actions.append((kind, car_id, _t(draw(st.integers(t1 + 1, end_ticks + 2 * TICKS)), 9)))
    if dnf and draw(st.integers(0, 3)) == 0:
        actions.append(("dnf", draw(st.sampled_from(ids)), _t(draw(st.integers(t1 + 1, end_ticks + TICKS)), 8)))
    if end and draw(st.booleans()):
        actions.append(("end", None, _t(end_ticks + 3 * TICKS, 7)))
    return Scenario(cars=cars, settings=settings, actions=actions, lights_out=_t(t1), start=_t(t0))


@st.composite
def qualifying_scenarios(draw, corrections: bool = True, end: bool = True) -> Scenario:
    cars = draw(car_lists())
    ids = [c.id for c in cars]
    duration = draw(st.integers(60, 300))
    settings = QualifyingSettings(
        car_ids=tuple(ids), duration_s=float(duration), min_lap_time_s=draw(st.integers(30, 80)) / 10
    )
    ts = draw(st.integers(0, 100_000 * TICKS))
    zero = ts + duration * TICKS
    actions: list[tuple[str, Optional[str], float]] = [("qualifying", None, _t(ts))]
    end_ticks = zero
    for i, car_id in enumerate(ids):
        t = ts + draw(st.integers(TICKS, 40 * TICKS))
        while t < zero + draw(st.integers(0, 20 * TICKS)):
            if draw(st.integers(0, 15)) != 0:
                actions.append(("cross", car_id, _t(t, i)))
            t += draw(st.integers(9 * TICKS, 16 * TICKS))
        end_ticks = max(end_ticks, t)
    if corrections:
        for _ in range(draw(st.integers(0, 3))):
            kind = draw(st.sampled_from(["add", "remove", "dnf"]))
            actions.append((kind, draw(st.sampled_from(ids)), _t(draw(st.integers(ts + 1, end_ticks)), 9)))
    if end and draw(st.booleans()):
        actions.append(("end", None, _t(end_ticks + TICKS, 7)))
    return Scenario(cars=cars, settings=settings, actions=actions, start=_t(ts))


def apply_action(engine: RaceEngine, action: tuple[str, Optional[str], float]) -> None:
    kind, car_id, t = action
    try:
        if kind == "sequence":
            engine.start_sequence_began(t)
        elif kind == "lights_out":
            engine.lights_out(t)
        elif kind == "qualifying":
            engine.start_qualifying(t)
        elif kind == "cross":
            engine.crossing(car_id, t, Origin.CAMERA)
        elif kind == "add":
            engine.add_lap(car_id, max(t, engine.now))
        elif kind == "remove":
            engine.remove_last_lap(car_id)
        elif kind == "dnf":
            engine.mark_dnf(car_id, t)
        elif kind == "end":
            engine.end_session(t)
    except EngineError:
        pass  # a command that doesn't fit the status is rejected, as in the app


def build(scenario: Scenario) -> RaceEngine:
    if isinstance(scenario.settings, RaceSettings):
        return RaceEngine.new_race(scenario.settings, scenario.cars)
    return RaceEngine.new_qualifying(scenario.settings, scenario.cars)


def run(scenario: Scenario, check=None) -> RaceEngine:
    """Apply every action in time order; call ``check(engine)`` after each one."""
    engine = build(scenario)
    for action in scenario.sorted_actions():
        apply_action(engine, action)
        if check is not None:
            check(engine)
    return engine
