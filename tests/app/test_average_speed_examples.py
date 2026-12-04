"""Example-based tests for speed per lap (SP-01 to SP-04)."""

import asyncio

import pytest
from app_helpers import make_service, row
from fastapi.testclient import TestClient

from race_engine import Lap
from app.server import create_app
from app.setup_store import Defaults, SetupError
from app.snapshot_view import lap_speed_kmh, lap_speeds


def test_lap_speed_is_track_length_over_lap_time():
    assert lap_speed_kmh(Lap(1, 0.0, 4.0, True), 7.2) == pytest.approx(7.2 / 4.0 * 3.6)


def test_hand_added_laps_and_no_length_give_no_speed():
    timed, manual = Lap(1, 0.0, 4.0, True), Lap(2, 4.0, 4.0, False, manual=True)
    assert lap_speed_kmh(manual, 8.0) is None
    assert lap_speed_kmh(timed, 0.0) is None
    assert lap_speed_kmh(None, 8.0) is None
    assert lap_speeds([timed, manual], 8.0) == (None, pytest.approx(8.0 / 4.0 * 3.6))  # last lap by hand
    assert lap_speeds([], 8.0) == (None, None)


def test_last_and_best_lap_speeds():
    laps = [Lap(1, 0.0, 5.0, True), Lap(2, 5.0, 9.0, True), Lap(3, 9.0, 14.0, True)]
    last, best = lap_speeds(laps, 10.0)
    assert last == pytest.approx(10 / 5 * 3.6) and best == pytest.approx(10 / 4 * 3.6)


def test_timing_screen_shows_the_last_laps_speed(tmp_path):
    service, clock, store, results, (nor, pia) = make_service(tmp_path)
    service.create_qualifying([nor.id, pia.id], minutes=1, min_lap_time_s=1, track_length_m=10.0)
    asyncio.run(service.start())
    for t, slot in ((1.0, 1), (2.0, 2), (6.0, 1)):
        clock.set(1000.0 + t)
        service.sim_key(slot)
    assert row(service, "NOR")["lap_speed"] == "7.2"  # 10 m in 5 s
    clock.set(1010.0)
    service.sim_key(1)
    assert row(service, "NOR")["lap_speed"] == "9.0"  # next lap: 10 m in 4 s
    assert row(service, "PIA")["lap_speed"] == ""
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
        assert r.status_code == 200 and r.json()["session"]["track_length_m"] == 0.0
        assert all(x["lap_speed"] == "" for x in r.json()["session"]["rows"])


def test_page_has_speed_controls(tmp_path):
    service, clock, store, results, cars = make_service(tmp_path)
    with TestClient(create_app(service, store, results)) as client:
        html = client.get("/").text
    for test_id in ("race-track-length-input", "qualifying-track-length-input"):
        assert f'data-testid="{test_id}"' in html
    assert 'class="speed-col">Lap km/h' in html and 'class="speed-col">Best lap km/h' in html
