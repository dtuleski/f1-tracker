"""Example-based tests for settings validation (BR-01 to BR-03)."""

import pytest
from engine_helpers import CARS, NOR

from race_engine import QualifyingSettings, RaceEngine, RaceSettings, ValidationError
from race_engine.validation import DEFAULT_LAPS, DEFAULT_MIN_LAP_TIME_S, DEFAULT_QUALIFYING_S

BY_ID = {c.id: c for c in CARS}


def make(**overrides):
    values = dict(car_ids=("nor", "pia"), grid_order=("nor", "pia"), laps=10, jump_start_penalty_s=5.0, min_lap_time_s=5.0)
    values.update(overrides)
    return RaceSettings(**values)


def test_valid_settings_are_accepted():
    RaceEngine.new_race(make(), CARS)


@pytest.mark.parametrize(
    "overrides, message",
    [
        (dict(car_ids=(), grid_order=()), "at least one car"),
        (dict(car_ids=("nor", "nor"), grid_order=("nor", "nor")), "only be picked once"),
        (dict(car_ids=("nor", "xxx"), grid_order=("nor", "xxx")), "Unknown car"),
        (dict(grid_order=("nor",)), "grid"),
        (dict(laps=0), "Laps"),
        (dict(laps=101), "Laps"),
        (dict(jump_start_penalty_s=61.0), "penalty"),
        (dict(min_lap_time_s=0.1), "Minimum lap time"),
    ],
)
def test_invalid_race_settings_are_rejected(overrides, message):
    with pytest.raises(ValidationError, match=message):
        RaceEngine.new_race(make(**overrides), CARS)


def test_more_than_four_cars_is_rejected():
    extra = [NOR.__class__(f"c{i}", 10 + i, "X", "XXX", "T", "#000", 20 + i) for i in range(5)]
    ids = tuple(c.id for c in extra)
    with pytest.raises(ValidationError, match="At most 4"):
        RaceEngine.new_race(make(car_ids=ids, grid_order=ids), extra)


def test_qualifying_duration_limits():
    with pytest.raises(ValidationError, match="Qualifying must last"):
        RaceEngine.new_qualifying(QualifyingSettings(("nor",), duration_s=30.0), CARS)
    RaceEngine.new_qualifying(QualifyingSettings(("nor",), duration_s=180.0), CARS)


def test_defaults_match_design():
    assert DEFAULT_LAPS == 10
    assert DEFAULT_MIN_LAP_TIME_S == 5.0
    assert DEFAULT_QUALIFYING_S == 180.0
    assert RaceSettings(("nor",), ("nor",), 10).min_lap_time_s == 5.0
