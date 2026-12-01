"""Example-based tests for average speed per car (SP-01 to SP-04)."""

import asyncio

import pytest
from app_helpers import make_service, row
from fastapi.testclient import TestClient

from race_engine import Lap
from app.server import create_app
from app.setup_store import Defaults, SetupError
from app.snapshot_view import average_speed_kmh


def test_average_speed_is_distance_over_time():
    laps = [Lap(1, 0.0, 5.0, True), Lap(2, 5.0, 9.0, True)]  # 2 laps of 7.2 m in 9 s
    assert average_speed_kmh(laps, 7.2) == pytest.approx(2 * 7.2 / 9 * 3.6)


def test_hand_added_laps_and_no_length_give_no_speed():
    timed, manual = Lap(1, 0.0, 4.0, True), Lap(2, 4.0, 4.0, False, manual=True)
    assert average_speed_kmh([timed, manual], 8.0) == pytest.approx(8.0 / 4.0 * 3.6)
    assert average_speed_kmh([manual], 8.0) is None
    assert average_speed_kmh([timed], 0.0) is None
    assert average_speed_kmh([], 8.0) is None


def test_qualifying_shows_each_cars_average(tmp_path):
    service, clock, store, results, (nor, pia) = make_service(tmp_path)
    service.create_qualifying([nor.id, pia.id], minutes=1, min_lap_time_s=1, track_length_m=10.0)
    asyncio.run(service.start())
    for t, slot in ((1.0, 1), (2.0, 2), (6.0, 1), (10.0, 1)):
        clock.set(1000.0 + t)
        service.sim_key(slot)
    # NOR: 2 laps (5 s and 4 s) of 10 m -> 20 m in 9 s = 8.0 km/h; PIA: no lap yet.
    assert row(service, "NOR")["avg_speed"] == "8.0"
    assert row(service, "PIA")["avg_speed"] == ""
    assert service.state()["session"]["track_length_m"] == 10.0


def test_track_length_is_saved_and_checked(tmp_path):
    service, clock, store, results, (nor, pia) = make_service(tmp_path)
    store.save_defaults(Defaults(track_length_m=7.5))
    assert store.get_defaults().track_length_m == 7.5
    with pytest.raises(SetupError):
        store.save_defaults(Defaults(track_length_m=-1))
    with TestClient(create_app(service, store, results)) as client:
        r = client.post("/api/race", json={
            "car_ids": [nor.id, pia.id], "grid_order": [nor.id, pia.id], "laps": 3,
            "jump_start_penalty_s": 5, "min_lap_time_s": 1, "track_length_m": 5000,
        })
        assert r.status_code == 400 and "Track length" in r.json()["error"]
        r = client.post("/api/qualifying", json={"car_ids": [nor.id], "minutes": 1, "min_lap_time_s": 1})
        assert r.status_code == 200 and r.json()["session"]["track_length_m"] == 0.0  # no length: no speeds
        assert all(x["avg_speed"] == "" for x in r.json()["session"]["rows"])


def test_page_has_speed_controls(tmp_path):
    service, clock, store, results, cars = make_service(tmp_path)
    with TestClient(create_app(service, store, results)) as client:
        html = client.get("/").text
    for test_id in ("race-track-length-input", "qualifying-track-length-input"):
        assert f'data-testid="{test_id}"' in html
    assert html.count('class="speed-col">Avg km/h') == 2
