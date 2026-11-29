"""Example-based tests for the web server, live updates and page (US-17, NFR-R4, NFR-R5, NFR-S1)."""

import re
import time

import pytest
from app_helpers import make_service
from fastapi.testclient import TestClient

from app.config import default_config
from app.server import STATIC_DIR, create_app


@pytest.fixture
def client(tmp_path):
    service, clock, store, results, cars = make_service(tmp_path)
    app = create_app(service, store, results)
    with TestClient(app) as c:
        c.cars = cars
        c.clock = clock
        yield c


def wait_for(client, predicate, timeout=2.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        state = client.get("/api/state").json()
        if predicate(state):
            return state
        time.sleep(0.01)
    raise AssertionError("state never matched")


def test_page_has_stable_test_ids(client):
    html = client.get("/").text
    for test_id in [
        "home-garage-button", "home-qualifying-button", "home-race-button", "home-sim-mode-select",
        "garage-save-button", "garage-number-input", "garage-code-input", "garage-tag-input",
        "qualifying-create-button", "race-create-button", "race-laps-input", "race-penalty-input",
        "timing-start-button", "timing-abort-button", "timing-end-button", "timing-tower",
        "timing-start-lights", "timing-final-lap-banner", "timing-chequered-flag",
        "results-winner", "results-table", "app-confirm-yes-button", "app-error-message",
    ]:
        assert f'data-testid="{test_id}"' in html, test_id
    # Every button in the page has a data-testid.
    for button in re.findall(r"<button[^>]*>", html):
        assert "data-testid" in button, button
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/app.css").status_code == 200
    # After an update the browser must revalidate the page and script, not reuse a stale copy.
    for path in ("/", "/static/app.js", "/static/app.css"):
        assert client.get(path).headers["cache-control"] == "no-cache", path
    assert (STATIC_DIR / "index.html").exists()


def test_garage_api_and_readable_errors(client):
    cars = client.get("/api/cars").json()
    assert [c["driver_code"] for c in cars] == ["NOR", "PIA"]
    r = client.post("/api/cars", json={"number": 4, "driver_name": "Max", "driver_code": "VER", "team": "Red Bull", "team_color": "#3671C6", "tag_id": 1})
    assert r.status_code == 400 and "Number 4 is already used by NOR" in r.json()["error"]
    r = client.post("/api/cars", json={"number": 1, "driver_name": "Max Verstappen", "driver_code": "ver", "team": "Red Bull", "team_color": "#3671C6", "tag_id": 1})
    assert r.status_code == 200 and r.json()["driver_code"] == "VER"
    assert client.delete(f"/api/cars/{r.json()['id']}").status_code == 200


def test_defaults_api(client):
    d = client.get("/api/defaults").json()
    assert d["laps"] == 10
    d["laps"] = 12
    assert client.put("/api/defaults", json=d).json()["laps"] == 12


def test_race_over_the_api_with_live_updates(client):
    ids = [c.id for c in client.cars]
    r = client.post("/api/race", json={"car_ids": ids, "grid_order": ids, "laps": 1, "jump_start_penalty_s": 5, "min_lap_time_s": 5})
    assert r.status_code == 200 and r.json()["session"]["status"] == "ready"
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["session"]["status"] == "ready"
        client.post("/api/session/start")
        wait_for(client, lambda s: s["session"]["status"] == "running")
        client.clock.advance(0.3)
        client.post("/api/sim/key", json={"slot": 1})
        # Updates keep coming; find the one with NOR's start crossing.
        for _ in range(50):
            state = ws.receive_json()
            if state["session"]["status"] == "running":
                break
    # A page that connects later (browser refresh) gets the current session.
    with client.websocket_connect("/ws") as ws2:
        assert ws2.receive_json()["session"]["status"] == "running"
    client.clock.advance(0.2)
    client.post("/api/sim/key", json={"slot": 2})
    client.clock.advance(12.0)
    client.post("/api/sim/key", json={"slot": 1})
    client.clock.advance(1.0)
    state = client.post("/api/sim/key", json={"slot": 2}).json()
    assert state["session"]["status"] == "finished"
    assert state["session"]["classification"]["winner"]["code"] == "NOR"
    assert client.get("/api/results").json() == [state["session"]["result_file"]]
    assert client.post("/api/session/close").json()["session"] is None


def test_invalid_session_requests(client):
    ids = [c.id for c in client.cars]
    r = client.post("/api/race", json={"car_ids": ids, "grid_order": ids, "laps": 0, "jump_start_penalty_s": 5, "min_lap_time_s": 5})
    assert r.status_code == 400 and "Laps must be between" in r.json()["error"]
    r = client.post("/api/session/end")
    assert r.status_code == 400 and "no session" in r.json()["error"]
    assert client.post("/api/sim/key", json={"slot": 9}).status_code == 422


def test_qualifying_and_default_grid(client):
    nor, pia = (c.id for c in client.cars)
    assert client.post("/api/qualifying", json={"car_ids": [nor, pia], "minutes": 1, "min_lap_time_s": 5}).status_code == 200
    client.post("/api/session/start")
    client.clock.advance(2); client.post("/api/sim/key", json={"slot": 2})
    client.clock.advance(11); client.post("/api/sim/key", json={"slot": 2})
    client.post("/api/session/end")
    assert client.post("/api/grid", json={"car_ids": [nor, pia]}).json()["grid_order"] == [pia, nor]


def test_sim_mode_switch(client):
    assert client.post("/api/sim", json={"mode": "auto"}).json()["source"]["mode"] == "auto"
    assert client.post("/api/sim", json={"mode": "keyboard"}).json()["source"]["mode"] == "keyboard"


def test_server_listens_on_this_macbook_only():
    assert default_config().host == "127.0.0.1"
