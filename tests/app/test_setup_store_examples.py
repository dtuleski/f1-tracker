"""Example-based tests for the garage and settings (US-1)."""

from dataclasses import replace

import pytest
from app_helpers import NOR, PIA

from camera.settings import CameraSettings
from race_engine import Car

from app.setup_store import Defaults, SetupError, SetupStore


@pytest.fixture
def store(tmp_path):
    return SetupStore(tmp_path)


def test_add_car_appears_in_list(store):
    saved = store.save_car(NOR)
    assert saved.id
    assert store.list_cars() == [saved]


def test_fifth_car_is_refused(store):
    for i in range(4):
        store.save_car(Car("", 10 + i, "Driver", "DRV", "Team", "#123456", 20 + i))
    with pytest.raises(SetupError, match="at most 4"):
        store.save_car(Car("", 50, "Driver", "DRV", "Team", "#123456", 30))


def test_duplicate_number_or_tag_is_refused_and_names_the_owner(store):
    store.save_car(NOR)
    with pytest.raises(SetupError, match="Number 4 is already used by NOR"):
        store.save_car(replace(PIA, number=4))
    with pytest.raises(SetupError, match="Tag 4 is already used by NOR"):
        store.save_car(replace(PIA, tag_id=4))


def test_edit_and_delete(store):
    car = store.save_car(NOR)
    edited = store.save_car(replace(car, driver_name="L. Norris", team_color="#FF8700"))
    assert edited.id == car.id
    assert store.list_cars() == [edited]
    store.delete_car(car.id)
    assert store.list_cars() == []


def test_cars_kept_after_restart(store, tmp_path):
    car = store.save_car(NOR)
    assert SetupStore(tmp_path).list_cars() == [car]


@pytest.mark.parametrize(
    "change, message",
    [
        (dict(driver_code="NO"), "3 letters"),
        (dict(team_color="orange"), "#FF8000"),
        (dict(number=100), "between 0 and 99"),
        (dict(driver_name=""), "Driver name"),
        (dict(tag_id=35), "Tag ID must be between 0 and 34"),
    ],
)
def test_invalid_car_details(store, change, message):
    with pytest.raises(SetupError, match=message):
        store.save_car(replace(NOR, **change))


def test_driver_code_is_upper_cased(store):
    assert store.save_car(replace(NOR, driver_code="nor")).driver_code == "NOR"


def test_defaults(store):
    assert store.get_defaults() == Defaults(laps=10, qualifying_minutes=3.0, jump_start_penalty_s=5.0, min_lap_time_s=5.0)
    store.save_defaults(Defaults(laps=15, qualifying_minutes=5.0, jump_start_penalty_s=3.0, min_lap_time_s=6.0))
    assert store.get_defaults().laps == 15


def test_qualifying_order_and_camera_settings(store):
    a = store.save_car(NOR)
    b = store.save_car(PIA)
    store.save_last_qualifying_order([b.id, a.id])
    store.save_camera_settings(CameraSettings(line_start=(0.1, 0.5), line_end=(0.9, 0.5), direction=-1))
    assert store.get_last_qualifying_order() == [b.id, a.id]
    store.delete_car(b.id)
    assert store.get_last_qualifying_order() == [a.id]
    assert store.get_camera_settings() == CameraSettings(line_start=(0.1, 0.5), line_end=(0.9, 0.5), direction=-1)


def test_suggested_tag_is_lowest_free(store):
    assert store.suggest_tag_id() == 0
    store.save_car(replace(NOR, tag_id=0))
    store.save_car(replace(PIA, tag_id=2))
    assert store.suggest_tag_id() == 1
