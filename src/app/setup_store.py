"""Setup Store (component C6): the garage and saved settings.

Files in the data folder:
- ``cars.json``: registered cars
- ``settings.json``: session defaults, camera settings, last qualifying order
"""

from __future__ import annotations

import json
import time as _time
import os
import re
import uuid
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, Optional

from camera.color_id import ColorProfile
from camera.light_gate import CarLook
from camera.constants import MAX_TAG_ID
from camera.settings import CameraSettings
from race_engine import Car
from race_engine.serialization import car_from_dict, car_to_dict
from race_engine.validation import (
    DEFAULT_JUMP_START_PENALTY_S,
    DEFAULT_LAPS,
    DEFAULT_MIN_LAP_TIME_S,
    DEFAULT_QUALIFYING_S,
    MAX_CARS,
)

_CODE = re.compile(r"^[A-Z]{3}$")
_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


class SetupError(ValueError):
    """Setup input that breaks a rule. The message is shown to the user."""


@dataclass(frozen=True)
class Defaults:
    laps: int = DEFAULT_LAPS
    qualifying_minutes: float = DEFAULT_QUALIFYING_S / 60
    jump_start_penalty_s: float = DEFAULT_JUMP_START_PENALTY_S
    min_lap_time_s: float = DEFAULT_MIN_LAP_TIME_S
    track_length_m: float = 0.0  # 0: not set, no speeds shown (SP-01)


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def normalize_car(car: Car) -> Car:
    """Trim text and upper-case the driver code."""
    return replace(
        car,
        driver_name=car.driver_name.strip(),
        driver_code=car.driver_code.strip().upper(),
        team=car.team.strip(),
        team_color=car.team_color.strip(),
    )


def validate_car(car: Car) -> None:
    if not (0 <= car.number <= 99):
        raise SetupError("Race number must be between 0 and 99.")
    if not car.driver_name or len(car.driver_name) > 40:
        raise SetupError("Driver name must be 1 to 40 characters.")
    if not _CODE.match(car.driver_code):
        raise SetupError("Driver code must be 3 letters, for example NOR.")
    if not car.team or len(car.team) > 30:
        raise SetupError("Team must be 1 to 30 characters.")
    if not _COLOR.match(car.team_color):
        raise SetupError("Team color must look like #FF8000.")
    if not (0 <= car.tag_id <= MAX_TAG_ID):
        raise SetupError(f"Tag ID must be between 0 and {MAX_TAG_ID}.")


MAX_TRACK_LENGTH_M = 1000.0


def check_track_length(length_m: float) -> None:
    if not (0 <= length_m <= MAX_TRACK_LENGTH_M):
        raise SetupError(f"Track length must be between 0 and {MAX_TRACK_LENGTH_M:g} m (0 means not set).")


class SetupStore:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.cars_file = self.data_dir / "cars.json"
        self.settings_file = self.data_dir / "settings.json"

    # ----- cars -----------------------------------------------------------

    def list_cars(self) -> list[Car]:
        data = _read_json(self.cars_file, {"cars": []})
        return [car_from_dict(c) for c in data.get("cars", [])]

    def get_car(self, car_id: str) -> Optional[Car]:
        return next((c for c in self.list_cars() if c.id == car_id), None)

    def save_car(self, car: Car) -> Car:
        """Add (empty id) or update a car. Enforces the 4-car limit and unique numbers and tags."""
        car = normalize_car(car)
        validate_car(car)
        cars = self.list_cars()
        others = [c for c in cars if c.id != car.id]
        if not car.id:
            if len(cars) >= MAX_CARS:
                raise SetupError(f"The garage holds at most {MAX_CARS} cars. Delete one first.")
            car = replace(car, id=f"c{uuid.uuid4().hex[:8]}")
        elif len(others) == len(cars):
            raise SetupError("That car no longer exists.")
        for other in others:
            if other.number == car.number:
                raise SetupError(f"Number {car.number} is already used by {other.driver_code}.")
            if other.tag_id == car.tag_id:
                raise SetupError(f"Tag {car.tag_id} is already used by {other.driver_code}.")
        updated = [car if c.id == car.id else c for c in cars] if len(others) < len(cars) else cars + [car]
        _write_json(self.cars_file, {"cars": [car_to_dict(c) for c in updated]})
        return car

    def delete_car(self, car_id: str) -> None:
        cars = self.list_cars()
        remaining = [c for c in cars if c.id != car_id]
        if len(remaining) == len(cars):
            raise SetupError("That car no longer exists.")
        _write_json(self.cars_file, {"cars": [car_to_dict(c) for c in remaining]})
        order = [i for i in self.get_last_qualifying_order() if i != car_id]
        self.save_last_qualifying_order(order)
        self.delete_color_profile(car_id)
        self.delete_car_look(car_id)

    # ----- settings -------------------------------------------------------

    def _settings(self) -> dict:
        return _read_json(self.settings_file, {})

    def _save_settings(self, settings: dict) -> None:
        _write_json(self.settings_file, settings)

    def get_defaults(self) -> Defaults:
        stored = self._settings().get("defaults", {})
        base = asdict(Defaults())
        base.update({k: v for k, v in stored.items() if k in base})
        return Defaults(
            laps=int(base["laps"]),
            qualifying_minutes=float(base["qualifying_minutes"]),
            jump_start_penalty_s=float(base["jump_start_penalty_s"]),
            min_lap_time_s=float(base["min_lap_time_s"]),
            track_length_m=float(base["track_length_m"]),
        )

    def save_defaults(self, defaults: Defaults) -> Defaults:
        check_track_length(defaults.track_length_m)
        settings = self._settings()
        settings["defaults"] = asdict(defaults)
        self._save_settings(settings)
        return defaults

    def suggest_tag_id(self) -> Optional[int]:
        """Lowest tag ID no car uses (CR-02), or None if all are taken."""
        used = {c.tag_id for c in self.list_cars()}
        return next((i for i in range(MAX_TAG_ID + 1) if i not in used), None)

    def get_camera_settings(self) -> CameraSettings:
        return CameraSettings.from_dict(self._settings().get("camera"))

    def save_camera_settings(self, camera: CameraSettings) -> CameraSettings:
        camera.validate()
        settings = self._settings()
        settings["camera"] = camera.to_dict()
        self._save_settings(settings)
        return camera

    # ----- learned car colors (CC-13) -----------------------------------

    def get_color_profiles(self) -> dict[str, ColorProfile]:
        """Car id -> learned colors; unreadable entries are skipped."""
        out = {}
        for car_id, d in self._settings().get("color_profiles", {}).items():
            try:
                out[car_id] = ColorProfile.from_dict(d)
            except (KeyError, TypeError, ValueError):
                continue
        return out

    def save_color_profile(self, car_id: str, profile: ColorProfile) -> None:
        if self.get_car(car_id) is None:
            raise SetupError("That car no longer exists.")
        settings = self._settings()
        settings.setdefault("color_profiles", {})[car_id] = profile.to_dict()
        self._save_settings(settings)

    def delete_color_profile(self, car_id: str) -> None:
        settings = self._settings()
        if car_id in settings.get("color_profiles", {}):
            del settings["color_profiles"][car_id]
            self._save_settings(settings)

    # ----- whole-car looks for the light gate (LG-02) ----------------------

    def get_car_looks(self) -> dict[str, CarLook]:
        out = {}
        for car_id, d in self._settings().get("car_looks", {}).items():
            try:
                out[car_id] = CarLook.from_dict(d)
            except (KeyError, TypeError, ValueError):
                continue
        return out

    def save_car_look(self, car_id: str, look: CarLook) -> None:
        if self.get_car(car_id) is None:
            raise SetupError("That car no longer exists.")
        settings = self._settings()
        settings.setdefault("car_looks", {})[car_id] = look.to_dict()
        self._save_settings(settings)

    def delete_car_look(self, car_id: str) -> None:
        settings = self._settings()
        if car_id in settings.get("car_looks", {}):
            del settings["car_looks"][car_id]
            self._save_settings(settings)

    # ----- empty track (CC-17) ---------------------------------------------

    @property
    def empty_track_file(self) -> Path:
        return self.data_dir / "empty-track.png"

    def save_empty_track(self, image) -> None:
        import cv2

        self.data_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.data_dir / "empty-track.tmp.png"
        if not cv2.imwrite(str(tmp), image):
            raise SetupError("The empty track picture could not be saved.")
        os.replace(tmp, self.empty_track_file)

    def get_empty_track(self):
        import cv2

        if not self.empty_track_file.exists():
            return None
        return cv2.imread(str(self.empty_track_file), cv2.IMREAD_COLOR)

    def empty_track_time(self) -> Optional[str]:
        if not self.empty_track_file.exists():
            return None
        return _time.strftime("%H:%M", _time.localtime(self.empty_track_file.stat().st_mtime))

    # ----- commentary voice (RC-16) ----------------------------------------

    def get_voice_settings(self):
        from .voice import VoiceSettings

        return VoiceSettings.from_dict(self._settings().get("voice"))

    def save_voice_settings(self, voice) -> None:
        settings = self._settings()
        settings["voice"] = voice.to_dict()
        self._save_settings(settings)

    def get_commentary_level(self) -> str:
        from .commentary import DEFAULT_LEVEL, LEVELS

        level = self._settings().get("commentary", {}).get("level", DEFAULT_LEVEL)
        return level if level in LEVELS else DEFAULT_LEVEL

    def save_commentary_level(self, level: str) -> None:
        from .commentary import LEVELS

        if level not in LEVELS:
            raise SetupError("Commentary is quiet, normal or chatty.")
        settings = self._settings()
        settings["commentary"] = {"level": level}
        self._save_settings(settings)

    def get_last_qualifying_order(self) -> list[str]:
        return list(self._settings().get("last_qualifying_order", []))

    def save_last_qualifying_order(self, order: list[str]) -> None:
        settings = self._settings()
        settings["last_qualifying_order"] = list(order)
        self._save_settings(settings)
