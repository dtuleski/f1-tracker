"""Example-based tests for the AprilTag / color setting in the app (CC-01, CC-02, CC-08 to CC-10)."""

import itertools
import time

import cv2
import numpy as np
import pytest
from app_helpers import NOR, PIA, make_service
from fastapi.testclient import TestClient

from camera.camera_source import CameraSource
from camera.capture import ScriptedFrames
from race_engine import Car
from app.server import create_app
from app.video_test_service import VideoTestService

VER = Car("", 1, "Max Verstappen", "VER", "Red Bull", "#3671C6", 3)


@pytest.fixture
def client(tmp_path):
    service, clock, store, results, cars = make_service(tmp_path, cars=(NOR, PIA, VER))
    frame = np.full((720, 1280, 3), 180, np.uint8)
    cam = CameraSource(
        clock,
        settings=store.get_camera_settings,
        make_frame_source=lambda d: ScriptedFrames(itertools.repeat(frame), on_read=lambda i: time.sleep(0.003)),
        color_cars=lambda: [(c.tag_id, c.team) for c in store.list_cars()],
    )
    service.sources["camera"] = cam
    video = VideoTestService(tmp_path / "data" / "video-test")
    with TestClient(create_app(service, store, results, video)) as c:
        c.cars = {car.driver_code: car for car in cars}
        c.tmp = tmp_path
        yield c


def put_settings(client, **changes):
    body = {"line_start": [0.1, 0.5], "line_end": [0.9, 0.5], "direction": 1, "roi_margin_px": 150, "tag_size_mm": 25}
    body.update(changes)
    return client.put("/api/camera/settings", json=body)


def use_camera(client):
    client.post("/api/camera/open", json={"device_index": 2})
    end = time.monotonic() + 3
    while client.get("/api/camera/status").json()["state"] != "running" and time.monotonic() < end:
        time.sleep(0.02)
    return client.post("/api/source", json={"kind": "camera"})


def test_mode_is_saved_and_the_camera_choice_is_kept(client):
    client.post("/api/camera/open", json={"device_index": 2})
    assert client.get("/api/camera/settings").json()["id_mode"] == "tag"
    r = put_settings(client, id_mode="color")
    assert r.status_code == 200 and r.json()["id_mode"] == "color" and r.json()["device_index"] == 2
    assert client.get("/api/camera/status").json()["id_mode"] == "color"
    # Saving the line without naming the mode keeps it.
    assert put_settings(client).json()["id_mode"] == "color"
    assert put_settings(client, id_mode="tag").json()["id_mode"] == "tag"


def test_color_session_needs_cars_color_can_tell_apart(client):
    put_settings(client, id_mode="color")
    assert use_camera(client).status_code == 200
    nor, pia, ver = (client.cars[c].id for c in ("NOR", "PIA", "VER"))
    r = client.post("/api/qualifying", json={"car_ids": [nor, pia], "minutes": 1, "min_lap_time_s": 5})
    assert r.status_code == 400 and "both McLaren" in r.json()["error"]
    r = client.post("/api/qualifying", json={"car_ids": [nor, ver], "minutes": 1, "min_lap_time_s": 5})
    assert r.status_code == 200


def test_tag_mode_and_simulation_allow_same_team(client):
    nor, pia = client.cars["NOR"].id, client.cars["PIA"].id
    put_settings(client, id_mode="color")  # simulation is the source: colors don't matter
    assert client.post("/api/qualifying", json={"car_ids": [nor, pia], "minutes": 1, "min_lap_time_s": 5}).status_code == 200
    client.post("/api/session/start")
    client.post("/api/session/end")
    client.post("/api/session/close")
    put_settings(client, id_mode="tag")
    use_camera(client)
    assert client.post("/api/qualifying", json={"car_ids": [nor, pia], "minutes": 1, "min_lap_time_s": 5}).status_code == 200


def test_mode_cant_change_during_a_session(client):
    nor, ver = client.cars["NOR"].id, client.cars["VER"].id
    client.post("/api/qualifying", json={"car_ids": [nor, ver], "minutes": 1, "min_lap_time_s": 5})
    r = put_settings(client, id_mode="color")
    assert r.status_code == 400 and "between sessions" in r.json()["error"]
    assert put_settings(client, line_start=[0.2, 0.5]).status_code == 200  # other changes still allowed


def color_video(tmp_path, fps=240, count=120):
    """The Red Bull driving up through the middle of a 640x360 clip."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).parents[1] / "camera"))
    from color_helpers import carpet, red_bull

    path = tmp_path / "color.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (640, 360))
    for k in range(count):
        big = red_bull(carpet(), (640, 650 - 1500 * k / fps))
        writer.write(cv2.resize(big, (640, 360)))
    writer.release()
    return path.read_bytes()


def test_video_test_uses_the_color_setting(client):
    put_settings(client, id_mode="color")
    client.post("/api/video-test/upload?name=IMG_0002.MOV", content=color_video(client.tmp), headers={"Content-Type": "application/octet-stream"})
    r = client.post("/api/video-test/run", json={"line_start": [0.1, 0.5], "line_end": [0.9, 0.5], "direction": -1, "tag_size_mm": 25})
    assert r.status_code == 200 and r.json()["id_mode"] == "color"
    end = time.monotonic() + 20
    while (s := client.get("/api/video-test/status").json())["state"] == "running" and time.monotonic() < end:
        time.sleep(0.05)
    assert s["state"] == "done", s
    p = s["report"]["passes"]
    assert [x["tag_id"] for x in p if x["counted"]] == [3]  # VER, found by color
    # The same clip by AprilTag finds nothing: there is no tag on this car.
    client.post("/api/video-test/run", json={"line_start": [0.1, 0.5], "line_end": [0.9, 0.5], "direction": -1, "tag_size_mm": 25, "id_mode": "tag"})
    end = time.monotonic() + 20
    while (s := client.get("/api/video-test/status").json())["state"] == "running" and time.monotonic() < end:
        time.sleep(0.05)
    assert s["report"]["passes"] == []
