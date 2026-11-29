"""Example-based tests for color identification (CC-03 to CC-08, CC-10)."""

import numpy as np
import pytest
from color_helpers import W, carpet, mclaren, red_bull

from camera.camera_source import CameraSource
from camera.color_id import ColorDetector, ColorSetupError, check_cars
from camera.geometry import Line
from camera.settings import CameraSettings, CameraSettingsError
from camera.video_test import analyze_frames
from race_engine import FakeClock

CARS = [(1, "McLaren"), (3, "Red Bull")]  # NOR, VER


def detector(cars=CARS):
    return ColorDetector(lambda: cars)


def found(dets):
    return {d.tag_id: d.center for d in dets}


def test_each_team_is_found_by_its_color():
    frame = red_bull(mclaren(carpet(), (400, 360)), (800, 360))
    got = found(detector().detect(frame, 1.0))
    assert set(got) == {1, 3}
    assert got[1] == pytest.approx((400, 360), abs=25)
    assert got[3] == pytest.approx((800, 360), abs=40)  # centre of the coloured parts, not of the body


def test_empty_track_finds_nothing():
    assert detector().detect(carpet(), 1.0) == []


def test_only_cars_in_the_garage_are_reported():
    frame = red_bull(mclaren(carpet(), (400, 360)), (800, 360))
    assert set(found(ColorDetector(lambda: [(1, "McLaren")]).detect(frame, 1.0))) == {1}
    assert ColorDetector(lambda: [(5, "Ferrari")]).detect(frame, 1.0) == []


def test_two_cars_of_one_team_both_get_the_detection():
    # The session check (CC-08) makes sure only one of them races.
    frame = mclaren(carpet(), (400, 360))
    assert set(found(ColorDetector(lambda: [(1, "McLaren"), (2, "McLaren")]).detect(frame, 1.0))) == {1, 2}


def test_black_and_white_camera_is_refused():
    with pytest.raises(ColorSetupError, match="black-and-white"):
        detector().detect(np.zeros((720, W), np.uint8), 1.0)


def test_reflection_beyond_the_line_ends_is_ignored():
    frame = mclaren(mclaren(carpet(), (400, 360)), (1150, 360))  # second one is "in the window"
    line = Line(100, 360, 700, 360, -1)
    assert found(detector().detect(frame, 1.0, line=line))[1] == pytest.approx((400, 360), abs=25)


def test_search_box_offsets_the_position():
    frame = mclaren(carpet(), (400, 360))
    got = found(detector().detect(frame, 1.0, box=(200, 100, 700, 600)))
    assert got[1] == pytest.approx((400, 360), abs=25)


def test_check_cars_rules():
    check_cars([("NOR", "McLaren"), ("VER", "Red Bull")])
    with pytest.raises(ColorSetupError, match="both McLaren"):
        check_cars([("NOR", "McLaren"), ("PIA", "McLaren")])
    with pytest.raises(ColorSetupError, match="no built-in color"):
        check_cars([("LEC", "Ferrari")])


def test_settings_keep_the_mode():
    s = CameraSettings(device_index=1, id_mode="color").validate()
    again = CameraSettings.from_dict(s.to_dict())
    assert again.id_mode == "color" and again.device_index == 1
    assert CameraSettings.from_dict({"device_index": 1}).id_mode == "tag"  # files from before this change
    with pytest.raises(CameraSettingsError):
        CameraSettings(id_mode="sound").validate()


def pass_frames(fps=24.0, count=40, speed=-900.0):
    """VER driving up the image through y=360 (arrow up = direction -1 for a left-to-right line)."""
    for k in range(count):
        t = 10 + k / fps
        yield t, red_bull(carpet(), (640, 650 + speed * (t - 10)))


LINE = Line(100, 360, 1180, 360, -1)


def test_live_camera_counts_a_color_pass():
    clock = FakeClock(start=0.0)
    settings = CameraSettings(line_start=(100 / 1280, 0.5), line_end=(1180 / 1280, 0.5), direction=-1, roi_margin_px=400, id_mode="color")
    cam = CameraSource(clock, settings=lambda: settings, color_cars=lambda: CARS)
    cam.configure(settings)
    events = []
    cam.start(events.append)
    for t, frame in pass_frames():
        cam.process_frame(frame, t)
    assert [e.tag_id for e in events] == [3]
    status = cam.camera_status()
    assert status["id_mode"] == "color" and status["mode_message"] == ""
    assert cam.preview_jpeg()[:2] == b"\xff\xd8"


def test_live_camera_in_color_mode_explains_a_mono_camera():
    clock = FakeClock(start=0.0)
    settings = CameraSettings(id_mode="color")
    cam = CameraSource(clock, settings=lambda: settings, color_cars=lambda: CARS)
    cam.configure(settings)
    cam.process_frame(np.zeros((720, W), np.uint8), 1.0)
    assert "black-and-white" in cam.camera_status()["mode_message"]


def test_video_test_by_color_counts_and_has_no_tag_size():
    report = analyze_frames(pass_frames(fps=240, count=200, speed=-900), LINE, 25, detector=detector())
    assert report["passes_counted"] == 1
    p = report["passes"][0]
    assert p["tag_id"] == 3 and p["read_pct"] == 100
    assert p["tag_px"] is None and p["fastest_read_m_s"] is None
