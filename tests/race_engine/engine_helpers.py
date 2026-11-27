"""Shared fixtures for example-based tests."""

from __future__ import annotations

from race_engine import Car, QualifyingSettings, RaceEngine, RaceSettings

NOR = Car("nor", 4, "Lando Norris", "NOR", "McLaren", "#FF8000", 4)
PIA = Car("pia", 81, "Oscar Piastri", "PIA", "McLaren", "#FF8000", 81)
VER = Car("ver", 1, "Max Verstappen", "VER", "Red Bull", "#3671C6", 1)
HAD = Car("had", 6, "Isack Hadjar", "HAD", "Red Bull", "#3671C6", 6)
CARS = [NOR, PIA, VER, HAD]


def race(
    car_ids=("nor", "pia"), grid=None, laps=10, penalty=5.0, min_lap=5.0, cars=CARS
) -> RaceEngine:
    settings = RaceSettings(
        car_ids=tuple(car_ids),
        grid_order=tuple(grid or car_ids),
        laps=laps,
        jump_start_penalty_s=penalty,
        min_lap_time_s=min_lap,
    )
    return RaceEngine.new_race(settings, cars)


def started_race(lights_out_at=0.0, **kwargs) -> RaceEngine:
    """Race with lights out at ``lights_out_at`` and no jump starts."""
    engine = race(**kwargs)
    engine.start_sequence_began(lights_out_at - 5.0)
    engine.lights_out(lights_out_at)
    return engine


def racing(engine: RaceEngine, start_offsets: dict[str, float] | None = None) -> RaceEngine:
    """Give every car its start crossing shortly after lights out."""
    for i, car_id in enumerate(engine.settings.grid_order):
        offset = (start_offsets or {}).get(car_id, 0.3 + 0.1 * i)
        engine.crossing(car_id, offset)
    return engine


def qualifying(car_ids=("nor", "pia"), duration=180.0, min_lap=5.0, cars=CARS) -> RaceEngine:
    settings = QualifyingSettings(car_ids=tuple(car_ids), duration_s=duration, min_lap_time_s=min_lap)
    return RaceEngine.new_qualifying(settings, cars)


def row(engine: RaceEngine, car_id: str, time: float | None = None):
    return next(r for r in engine.snapshot(time).rows if r.car_id == car_id)
