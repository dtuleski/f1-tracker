"""Settings validation and defaults (business rules BR-01 to BR-03)."""

from __future__ import annotations

from typing import Iterable, Mapping

from .models import Car, QualifyingSettings, RaceSettings

MAX_CARS = 4

DEFAULT_LAPS = 10
DEFAULT_QUALIFYING_S = 180.0
DEFAULT_JUMP_START_PENALTY_S = 5.0
DEFAULT_MIN_LAP_TIME_S = 5.0

MIN_LAPS, MAX_LAPS = 1, 100
MIN_PENALTY_S, MAX_PENALTY_S = 0.0, 60.0
MIN_LAP_TIME_LOW_S, MIN_LAP_TIME_HIGH_S = 0.5, 60.0
MIN_QUALIFYING_S, MAX_QUALIFYING_S = 60.0, 1800.0


class ValidationError(ValueError):
    """Settings or input that break a business rule. The message is shown to the user."""


def _check_cars(car_ids: Iterable[str], cars_by_id: Mapping[str, Car]) -> list[str]:
    ids = list(car_ids)
    if not ids:
        raise ValidationError("Pick at least one car.")
    if len(ids) > MAX_CARS:
        raise ValidationError(f"At most {MAX_CARS} cars can race.")
    if len(set(ids)) != len(ids):
        raise ValidationError("Each car can only be picked once.")
    unknown = [car_id for car_id in ids if car_id not in cars_by_id]
    if unknown:
        raise ValidationError(f"Unknown car: {', '.join(unknown)}.")
    return ids


def _check_min_lap(min_lap_time_s: float) -> None:
    if not (MIN_LAP_TIME_LOW_S <= min_lap_time_s <= MIN_LAP_TIME_HIGH_S):
        raise ValidationError(
            f"Minimum lap time must be between {MIN_LAP_TIME_LOW_S:g} and {MIN_LAP_TIME_HIGH_S:g} seconds."
        )


def validate_race_settings(settings: RaceSettings, cars_by_id: Mapping[str, Car]) -> None:
    """Raise ValidationError if the race settings break BR-01."""
    ids = _check_cars(settings.car_ids, cars_by_id)
    if sorted(settings.grid_order) != sorted(ids):
        raise ValidationError("The grid must contain exactly the cars in the race, each once.")
    if isinstance(settings.laps, bool) or not isinstance(settings.laps, int):
        raise ValidationError("Laps must be a whole number.")
    if not (MIN_LAPS <= settings.laps <= MAX_LAPS):
        raise ValidationError(f"Laps must be between {MIN_LAPS} and {MAX_LAPS}.")
    if not (MIN_PENALTY_S <= settings.jump_start_penalty_s <= MAX_PENALTY_S):
        raise ValidationError(
            f"Jump start penalty must be between {MIN_PENALTY_S:g} and {MAX_PENALTY_S:g} seconds."
        )
    _check_min_lap(settings.min_lap_time_s)


def validate_qualifying_settings(settings: QualifyingSettings, cars_by_id: Mapping[str, Car]) -> None:
    """Raise ValidationError if the qualifying settings break BR-02."""
    _check_cars(settings.car_ids, cars_by_id)
    if not (MIN_QUALIFYING_S <= settings.duration_s <= MAX_QUALIFYING_S):
        raise ValidationError(
            f"Qualifying must last between {MIN_QUALIFYING_S / 60:g} and {MAX_QUALIFYING_S / 60:g} minutes."
        )
    _check_min_lap(settings.min_lap_time_s)
