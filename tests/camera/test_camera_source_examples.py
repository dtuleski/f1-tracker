"""Example-based tests for the camera crossing source (CR-10 to CR-16, CR-32, US-3, US-4, US-11)."""

import itertools
import time

import pytest
from camera_helpers import blank, pass_frames

from camera.camera_source import DISCONNECTED, ERROR, RUNNING, CameraSource
from camera.capture import ScriptedFrames
from camera.settings import CameraSettings
from race_engine import FakeClock, Origin

SETTINGS = CameraSettings(line_start=(0.0, 0.5), line_end=(1.0, 0.5), direction=1)


def source(clock=None, settings=SETTINGS, **kwargs):
    cam = CameraSource(clock or FakeClock(), settings=lambda: settings, **kwargs)
    cam.configure(settings)
    return cam


def test_tag_crossing_through_full_pipeline():
    cam = source()
    events = []
    cam.start(events.append)
    # 400 px/s at 100 fps: the tag centre reaches y=400 at t = 10 + 100/400 = 10.25
    for t, frame in pass_frames({3: 640}, y_start=300, speed_px_s=400, fps=100, count=60):
        cam.process_frame(frame, t)
    assert len(events) == 1
    assert events[0].tag_id == 3 and events[0].origin is Origin.CAMERA
    assert events[0].time == pytest.approx(10.25, abs=0.003)
    status = cam.camera_status()
    assert status["fps_measured"] == pytest.approx(100, rel=0.02)
    assert status["last_pass_frames"]["3"] > 10
    assert cam.preview_jpeg()[:2] == b"\xff\xd8"  # JPEG


def test_two_cars_side_by_side():
    cam = source()
    events = []
    cam.start(events.append)
    for t, frame in pass_frames({1: 560, 2: 720}, y_start=320, speed_px_s=600, fps=100, count=30):
        cam.process_frame(frame, t)
    assert sorted(e.tag_id for e in events) == [1, 2]


def test_preview_only_when_not_active_source():
    # CR-32: without a handler the camera still tracks tags but reports nothing.
    cam = source()
    found = []
    for t, frame in pass_frames({3: 640}, y_start=300, speed_px_s=400, fps=100, count=60):
        found += cam.process_frame(frame, t)
    assert len(found) == 1
    assert cam.camera_status()["frames"] == 60


def test_without_line_no_crossings_but_tags_seen():
    cam = source(settings=CameraSettings())
    events = []
    cam.start(events.append)
    for t, frame in pass_frames({3: 640}, y_start=300, speed_px_s=400, fps=100, count=60):
        cam.process_frame(frame, t)
    assert events == []
    assert cam.camera_status()["has_line"] is False


def wait(predicate, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_thread_reads_frames_then_reports_disconnect_and_reopens():
    clock = FakeClock()
    frames = list(pass_frames({3: 640}, y_start=300, speed_px_s=400, fps=100, count=60))
    opened = []

    def make(device):
        opened.append(device)
        if len(opened) > 1:
            return ScriptedFrames(iter([]))  # camera came back but sends nothing
        return ScriptedFrames(iter(f for _, f in frames), on_read=lambda i: clock.set(frames[i][0]))

    cam = CameraSource(clock, settings=lambda: SETTINGS, make_frame_source=make, fail_after=0.05, reopen_interval=0.05)
    events = []
    cam.start(events.append)
    cam.open(0)
    try:
        assert wait(lambda: len(events) == 1)
        assert wait(lambda: cam.state == DISCONNECTED)
        assert wait(lambda: len(opened) >= 2)  # tries to reopen
    finally:
        cam.close()
    assert cam.state == "closed"


def test_open_failure_shows_message():
    cam = CameraSource(FakeClock(), settings=lambda: SETTINGS, make_frame_source=lambda d: ScriptedFrames(iter([]), fail_open=True), reopen_interval=0.05)
    cam.open(0)
    try:
        assert wait(lambda: cam.state == ERROR)
        assert "No camera found" in cam.camera_status()["message"]
        assert cam.status().running is False
    finally:
        cam.close()


def test_running_state_with_endless_frames():
    clock = FakeClock()

    def make(device):
        return ScriptedFrames(itertools.repeat(blank()), on_read=lambda i: (clock.advance(0.01), time.sleep(0.002)))

    cam = CameraSource(clock, settings=lambda: SETTINGS, make_frame_source=make)
    cam.open(0)
    try:
        assert wait(lambda: cam.state == RUNNING and cam.camera_status()["frames"] > 5)
        assert cam.status().running
    finally:
        cam.close()
