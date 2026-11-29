"""Example-based tests for the slow-motion video test in the app (VT-01 to VT-10)."""

import time

import cv2
import numpy as np
import pytest
from app_helpers import make_service
from fastapi.testclient import TestClient

from camera.tags import render_tag
from app.server import create_app
from app.video_test_service import VideoTestService

W, H, FPS = 640, 360, 240


def video_bytes(tmp_path, fps=FPS, count=96):
    """A tag (tag 4, NOR in the test garage) moving down through y=180 at 500 px/s."""
    path = tmp_path / "clip.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H), False)
    tag = render_tag(4, 40)
    for k in range(count):
        frame = np.full((H, W), 200, np.uint8)
        y = int(60 + 500 * k / fps)
        frame[y : y + tag.shape[0], 300 : 300 + tag.shape[1]] = tag
        writer.write(frame)
    writer.release()
    return path.read_bytes()


@pytest.fixture
def client(tmp_path):
    service, clock, store, results, cars = make_service(tmp_path)
    video = VideoTestService(tmp_path / "data" / "video-test")
    with TestClient(create_app(service, store, results, video)) as c:
        c.cars, c.folder = cars, video.folder
        yield c


def upload(client, data, name="IMG_0001.MOV"):
    return client.post(f"/api/video-test/upload?name={name}", content=data, headers={"Content-Type": "application/octet-stream"})


def wait_done(client, timeout=20.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        s = client.get("/api/video-test/status").json()
        if s["state"] in ("done", "error"):
            return s
        time.sleep(0.05)
    raise AssertionError(f"video test never finished: {s}")


LINE = {"line_start": [0.0, 0.5], "line_end": [1.0, 0.5]}  # y = 180 px, left to right


def test_upload_shows_info_and_first_frame(client, tmp_path):
    assert client.get("/api/video-test/status").json()["state"] == "empty"
    s = upload(client, video_bytes(tmp_path)).json()
    assert s["state"] == "ready" and s["file"] == "IMG_0001.MOV"
    assert s["video"]["fps"] == pytest.approx(240) and s["video"]["slow_motion"]
    assert (s["video"]["width"], s["video"]["height"], s["video"]["frames"]) == (W, H, 96)
    r = client.get("/api/video-test/frame.jpg")
    assert r.status_code == 200 and r.content[:2] == b"\xff\xd8"
    assert [p.name for p in client.folder.iterdir()] == ["video.mov"]


def test_run_reports_each_pass(client, tmp_path):
    upload(client, video_bytes(tmp_path))
    r = client.post("/api/video-test/run", json={**LINE, "direction": 1, "tag_size_mm": 25})
    assert r.status_code == 200 and r.json()["state"] == "running"
    s = wait_done(client)
    assert s["state"] == "done", s
    report = s["report"]
    assert report["frames_processed"] == 96 and report["passes_counted"] == 1
    p = report["passes"][0]
    assert p["tag_id"] == 4 and p["counted"] and p["read_pct"] >= 95
    assert p["fastest_read_m_s"] == pytest.approx(500 / (p["tag_px"] / 25) / 1000, rel=0.1)


def test_wrong_direction_is_not_counted(client, tmp_path):
    upload(client, video_bytes(tmp_path))
    client.post("/api/video-test/run", json={**LINE, "direction": -1, "tag_size_mm": 25})
    report = wait_done(client)["report"]
    assert report["passes_counted"] == 0 and len(report["passes"]) == 1


def test_crossings_never_reach_a_session(client, tmp_path):
    nor, pia = (c.id for c in client.cars)
    client.post("/api/qualifying", json={"car_ids": [nor, pia], "minutes": 1, "min_lap_time_s": 5})
    upload(client, video_bytes(tmp_path))
    client.post("/api/video-test/run", json={**LINE, "direction": 1, "tag_size_mm": 25})
    assert wait_done(client)["report"]["passes_counted"] == 1
    rows = client.get("/api/state").json()["session"]["rows"]
    assert all(r["laps"] == 0 for r in rows)


def test_refused_while_a_session_is_running(client, tmp_path):
    nor, pia = (c.id for c in client.cars)
    client.post("/api/qualifying", json={"car_ids": [nor, pia], "minutes": 1, "min_lap_time_s": 5})
    client.post("/api/session/start")
    upload(client, video_bytes(tmp_path))
    r = client.post("/api/video-test/run", json={**LINE, "direction": 1, "tag_size_mm": 25})
    assert r.status_code == 400 and "Finish the running session" in r.json()["error"]


def test_readable_errors(client, tmp_path):
    r = client.post("/api/video-test/run", json={**LINE, "direction": 1, "tag_size_mm": 25})
    assert r.status_code == 400 and "Choose a video first" in r.json()["error"]
    assert client.get("/api/video-test/frame.jpg").status_code == 404
    r = upload(client, b"hello", name="notes.txt")
    assert r.status_code == 400 and ".MOV" in r.json()["error"]
    r = upload(client, b"not a video" * 50)
    assert r.status_code == 400 and "can't be read" in r.json()["error"]
    assert client.get("/api/video-test/status").json()["state"] == "empty"
    upload(client, video_bytes(tmp_path))
    r = client.post("/api/video-test/run", json={"direction": 1, "tag_size_mm": 25})
    assert r.status_code == 400 and "Click the start and the end" in r.json()["error"]
    r = client.post("/api/video-test/run", json={**LINE, "direction": 1, "tag_size_mm": 40})
    assert r.status_code == 400 and "Tag size" in r.json()["error"]


def test_normal_speed_copy_warns(client, tmp_path):
    s = upload(client, video_bytes(tmp_path, fps=30, count=12)).json()
    assert not s["video"]["slow_motion"] and "All Photos Data" in s["video"]["warning"]


def test_new_upload_replaces_the_old_video(client, tmp_path):
    upload(client, video_bytes(tmp_path))
    client.post("/api/video-test/run", json={**LINE, "direction": 1, "tag_size_mm": 25})
    wait_done(client)
    s = upload(client, video_bytes(tmp_path), name="second.mp4").json()
    assert s["state"] == "ready" and s["report"] is None and s["file"] == "second.mp4"
    assert [p.name for p in client.folder.iterdir()] == ["video.mp4"]
