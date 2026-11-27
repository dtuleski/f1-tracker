"""Example-based tests for camera integration in the app (CR-30 to CR-32, US-2 to US-4, NFR-R3)."""

import itertools
import time

import pytest
from app_helpers import make_service
from fastapi.testclient import TestClient

from camera.camera_source import CameraSource
from camera.capture import ScriptedFrames
from camera.line_crossing import LineCrossing
from camera.tags import render_tag
from race_engine import CrossingEvent

from app.server import create_app


def frame_with_tag(tag_id):
    import numpy as np

    frame = np.full((800, 1280), 200, np.uint8)
    tag = render_tag(tag_id, 35)
    frame[300 : 300 + tag.shape[0], 600 : 600 + tag.shape[1]] = tag
    return frame


def endless(tag_id):
    frame = frame_with_tag(tag_id)
    return lambda device: ScriptedFrames(itertools.repeat(frame), on_read=lambda i: time.sleep(0.003))


@pytest.fixture
def setup(tmp_path):
    def build(factory):
        service, clock, store, results, cars = make_service(tmp_path)
        cam = CameraSource(clock, settings=store.get_camera_settings, make_frame_source=factory, reopen_interval=0.05)
        service.sources["camera"] = cam
        client = TestClient(create_app(service, store, results))
        client.__enter__()
        built.append(client)
        return client, service, cam, cars, clock

    built = []
    yield build
    for client in built:
        client.__exit__(None, None, None)


def wait_status(client, predicate, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        s = client.get("/api/camera/status").json()
        if predicate(s):
            return s
        time.sleep(0.02)
    raise AssertionError(f"camera status never matched: {s}")


def test_open_camera_preview_and_seen_tags(setup):
    client, service, cam, cars, _ = setup(endless(4))
    client.post("/api/camera/open", json={"device_index": 0})
    s = wait_status(client, lambda s: s["state"] == "running" and 4 in s["seen_tags"])
    assert s["width"] == 1280
    for _ in range(50):  # the first preview image is made just after the first frame is processed
        r = client.get("/api/camera/preview.mjpg?once=1")
        if r.status_code == 200:
            break
        time.sleep(0.02)
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert client.get("/api/state").json()["camera"]["state"] == "running"
    client.post("/api/camera/close")
    assert client.get("/api/camera/status").json()["state"] == "closed"


def test_missing_camera_shows_readable_message(setup):
    client, *_ = setup(lambda d: ScriptedFrames(iter([]), fail_open=True))
    client.post("/api/camera/open", json={"device_index": 0})
    s = wait_status(client, lambda s: s["state"] == "error")
    assert "No camera found" in s["message"]
    r = client.post("/api/source", json={"kind": "camera"})
    assert r.status_code == 400 and "Open the camera" in r.json()["error"]


def test_camera_settings_saved_and_validated(setup):
    client, service, cam, *_ = setup(endless(4))
    r = client.put("/api/camera/settings", json={"line_start": [0.5, 0.5], "line_end": [0.51, 0.5], "direction": 1, "roi_margin_px": 150, "tag_size_mm": 15})
    assert r.status_code == 400 and "too short" in r.json()["error"]
    r = client.put("/api/camera/settings", json={"line_start": [0.0, 0.5], "line_end": [1.0, 0.5], "direction": -1, "roi_margin_px": 120, "tag_size_mm": 15})
    assert r.status_code == 200
    saved = client.get("/api/camera/settings").json()
    assert saved["line_start"] == [0.0, 0.5] and saved["direction"] == -1 and saved["roi_margin_px"] == 120


def test_source_switching_rules_and_crossing_handoff(setup):
    client, service, cam, (nor, pia), clock = setup(endless(4))
    client.post("/api/camera/open", json={"device_index": 0})
    wait_status(client, lambda s: s["state"] == "running")
    assert client.post("/api/source", json={"kind": "camera"}).json()["source"]["kind"] == "camera"

    ids = [nor.id, pia.id]
    client.post("/api/race", json={"car_ids": ids, "grid_order": ids, "laps": 3, "jump_start_penalty_s": 5, "min_lap_time_s": 5})
    client.post("/api/session/start")
    end = time.monotonic() + 2
    while client.get("/api/state").json()["session"]["status"] != "running" and time.monotonic() < end:
        time.sleep(0.01)

    # Switching during a session is refused (CR-30).
    r = client.post("/api/source", json={"kind": "sim"})
    assert r.status_code == 400 and "Finish or end" in r.json()["error"]

    # A crossing from the camera thread reaches the race through the event loop.
    t = clock.now()
    cam._emit(LineCrossing(CrossingEvent(tag_id=nor.tag_id, time=t + 0.3), frames_seen=5))
    cam._emit(LineCrossing(CrossingEvent(tag_id=nor.tag_id, time=t + 12.3), frames_seen=5))
    end = time.monotonic() + 2
    while time.monotonic() < end:
        rows = client.get("/api/state").json()["session"]["rows"]
        if next(r for r in rows if r["code"] == "NOR")["laps"] == 1:
            break
        time.sleep(0.01)
    nor_row = next(r for r in client.get("/api/state").json()["session"]["rows"] if r["code"] == "NOR")
    assert nor_row["laps"] == 1

    client.post("/api/session/end")
    client.post("/api/session/close")
    # Closing the camera falls back to simulation.
    assert client.post("/api/camera/close").status_code == 200
    assert client.get("/api/state").json()["source"]["kind"] == "sim"


def test_tag_sheet_page_and_suggested_tag(setup):
    client, service, cam, cars, _ = setup(endless(4))
    html = client.get("/tags?size_mm=18").text
    assert "<svg" in html and 'width="210mm"' in html
    for test_id in ("tags-size-input", "tags-print-button", "tags-update-button"):
        assert f'data-testid="{test_id}"' in html
    assert client.get("/tags?size_mm=99").status_code == 200  # clamped to 25 mm
    assert client.get("/api/cars/suggest-tag").json()["tag_id"] == 0


def test_page_has_camera_controls(setup):
    client, *_ = setup(endless(4))
    html = client.get("/").text
    for test_id in (
        "home-camera-button", "home-source-sim-button", "home-source-camera-button", "camera-preview-image",
        "camera-open-button", "camera-close-button", "camera-direction-button", "camera-save-button",
        "camera-margin-input", "camera-status", "camera-seen-list", "camera-tag-sheet-link", "timing-camera-warning",
    ):
        assert f'data-testid="{test_id}"' in html, test_id
