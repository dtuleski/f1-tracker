"""Example-based tests for color identification with learned colors (CC-03 to CC-16)."""

import numpy as np
import pytest
from color_helpers import H, W, around, carpet, lamp, mclaren, red_bull

from camera.camera_source import CameraSource
from camera.color_id import (
    ColorDetector,
    ColorProfile,
    ColorSetupError,
    check_cars,
    empty_track_image,
    learn_profile,
    similarity,
)
from camera.geometry import Line
from camera.settings import CameraSettings, CameraSettingsError
from camera.video_test import analyze_frames
from race_engine import FakeClock

LINE = Line(100, 360, 1180, 360, -1)  # left to right across the middle; arrow up
NOR_PROFILE = learn_profile(mclaren(carpet(), (640, 360)), around((640, 360)))
VER_PROFILE = learn_profile(red_bull(carpet(), (640, 360)), around((640, 360)))
CARS = [(1, NOR_PROFILE), (3, VER_PROFILE)]


def detector(cars=CARS):
    return ColorDetector(lambda: cars)


def found(dets):
    return {d.tag_id: d.center for d in dets}


def test_learned_profiles_tell_the_cars_apart():
    assert sum(NOR_PROFILE.hist) == pytest.approx(1.0) and sum(VER_PROFILE.hist) == pytest.approx(1.0)
    assert similarity(NOR_PROFILE.hist, NOR_PROFILE.hist) == pytest.approx(1.0)
    assert similarity(NOR_PROFILE.hist, VER_PROFILE.hist) < 0.5
    assert 120 < NOR_PROFILE.length < 145  # a 180 px car at 1280 wide is 135 px at 960 wide
    assert ColorProfile.from_dict(NOR_PROFILE.to_dict()).hist == pytest.approx(NOR_PROFILE.hist, abs=1e-4)


def test_learning_takes_only_what_is_in_the_box():
    frame = red_bull(mclaren(carpet(), (400, 360)), (800, 360))
    assert similarity(learn_profile(frame, around((400, 360))).hist, NOR_PROFILE.hist) > 0.9
    assert similarity(learn_profile(frame, around((800, 360))).hist, VER_PROFILE.hist) > 0.9
    with pytest.raises(ColorSetupError, match="too small or too dull"):
        learn_profile(frame, around((640, 600)))  # empty carpet
    with pytest.raises(ColorSetupError, match="black-and-white"):
        learn_profile(np.zeros((H, W), np.uint8), around((640, 360)))


def lit_track():
    return lamp(carpet(), (640, 360))


def test_empty_track_keeps_lit_carpet_out_of_learning():
    # Without the empty track, a box that catches the lit carpet learns the carpet's color.
    car_in_light = lamp(red_bull(carpet(), (640, 360)), (640, 360))
    box = (500, 150, 780, 570)
    polluted = learn_profile(car_in_light, box)
    clean = learn_profile(car_in_light, box, empty_track_image(lit_track()))
    assert similarity(clean.hist, VER_PROFILE.hist) > 0.85
    assert similarity(polluted.hist, VER_PROFILE.hist) < similarity(clean.hist, VER_PROFILE.hist)
    with pytest.raises(ColorSetupError, match="different from the empty track"):
        learn_profile(lit_track(), box, empty_track_image(lit_track()))


def test_empty_track_stops_lit_carpet_becoming_a_car():
    empty = empty_track_image(lit_track())
    with_empty = ColorDetector(lambda: CARS, empty_track=lambda: empty)
    assert with_empty.detect(lit_track(), 1.0) == []
    # A car driving through the light is still found, and only once.
    got = found(with_empty.detect(lamp(mclaren(carpet(), (640, 360)), (640, 360)), 1.0))
    assert set(got) == {1} and got[1] == pytest.approx((640, 360), abs=30)


def test_empty_track_of_another_size_is_ignored_with_a_warning():
    small = empty_track_image(carpet()[:, :640])
    d = ColorDetector(lambda: CARS, empty_track=lambda: small)
    assert set(found(d.detect(mclaren(carpet(), (640, 360)), 1.0))) == {1}
    assert "take the empty track again" in d.warning


def test_each_car_is_found_by_its_learned_colors():
    frame = red_bull(mclaren(carpet(), (400, 360)), (800, 360))
    got = found(detector().detect(frame, 1.0))
    assert set(got) == {1, 3}
    assert got[1] == pytest.approx((400, 360), abs=30)
    assert got[3] == pytest.approx((800, 360), abs=40)


def test_a_car_is_never_reported_as_two():
    # Live, the Red Bull's red wing and orange body came out as two cars; parts of one car stay one car.
    for frame in (red_bull(carpet(), (640, 360)), mclaren(carpet(), (640, 360))):
        assert len(detector().detect(frame, 1.0)) == 1


def test_empty_track_and_unknown_colors_find_nothing():
    assert detector().detect(carpet(), 1.0) == []
    green = carpet()
    green[300:420, 600:670] = (40, 200, 40)
    assert detector().detect(green, 1.0) == []


def test_small_spot_is_ignored():
    spot = carpet()
    spot[350:362, 640:652] = (0, 128, 255)  # a papaya speck, far smaller than the car
    assert detector().detect(spot, 1.0) == []


def test_only_learned_cars_are_reported():
    frame = red_bull(mclaren(carpet(), (400, 360)), (800, 360))
    assert set(found(ColorDetector(lambda: [(1, NOR_PROFILE)]).detect(frame, 1.0))) == {1}
    assert ColorDetector(lambda: []).detect(frame, 1.0) == []


def test_black_and_white_camera_is_refused():
    with pytest.raises(ColorSetupError, match="black-and-white"):
        detector().detect(np.zeros((H, W), np.uint8), 1.0)


def test_reflection_beyond_the_line_ends_is_ignored():
    frame = mclaren(mclaren(carpet(), (400, 360)), (1150, 360))  # second one is "in the window"
    line = Line(100, 360, 700, 360, -1)
    got = detector().detect(frame, 1.0, line=line)
    assert len(got) == 1 and got[0].center == pytest.approx((400, 360), abs=30)


def test_search_box_offsets_the_position():
    got = found(detector().detect(mclaren(carpet(), (400, 360)), 1.0, box=(200, 100, 700, 600)))
    assert got[1] == pytest.approx((400, 360), abs=30)


def test_check_cars_rules():
    check_cars([("NOR", NOR_PROFILE), ("VER", VER_PROFILE)])
    with pytest.raises(ColorSetupError, match="Teach NOR's colors"):
        check_cars([("NOR", None), ("VER", VER_PROFILE)])
    with pytest.raises(ColorSetupError, match="NOR and PIA look alike"):
        check_cars([("NOR", NOR_PROFILE), ("PIA", NOR_PROFILE)])


def test_settings_keep_the_mode():
    s = CameraSettings(device_index=1, id_mode="color").validate()
    again = CameraSettings.from_dict(s.to_dict())
    assert again.id_mode == "color" and again.device_index == 1
    assert CameraSettings.from_dict({"device_index": 1}).id_mode == "tag"  # files from before this change
    with pytest.raises(CameraSettingsError):
        CameraSettings(id_mode="sound").validate()


def pass_frames(fps=24.0, count=16, speed=-900.0):
    """VER driving up the image through y=360."""
    for k in range(count):
        t = 10 + k / fps
        yield t, red_bull(carpet(), (640, 650 + speed * (t - 10)))


def color_camera(clock, cars=CARS):
    settings = CameraSettings(
        line_start=(100 / W, 0.5), line_end=(1180 / W, 0.5), direction=-1, roi_margin_px=400, id_mode="color"
    )
    cam = CameraSource(clock, settings=lambda: settings, color_cars=lambda: cars)
    cam.configure(settings)
    return cam


def test_live_camera_counts_a_color_pass():
    cam = color_camera(FakeClock(start=0.0))
    events = []
    cam.start(events.append)
    for t, frame in pass_frames():
        cam.process_frame(frame, t)
    assert [e.tag_id for e in events] == [3]
    status = cam.camera_status()
    assert status["id_mode"] == "color" and status["mode_message"] == ""
    assert cam.preview_jpeg()[:2] == b"\xff\xd8"


def test_live_camera_in_color_mode_explains_a_mono_camera():
    cam = color_camera(FakeClock(start=0.0))
    cam.process_frame(np.zeros((H, W), np.uint8), 1.0)
    assert "black-and-white" in cam.camera_status()["mode_message"]


def test_learning_from_the_camera_needs_it_open():
    cam = color_camera(FakeClock(start=0.0))
    cam.process_frame(mclaren(carpet(), (640, 360)), 1.0)
    with pytest.raises(ColorSetupError, match="Open the camera"):
        cam.learn_color((0.4, 0.3, 0.6, 0.7))
    with pytest.raises(ColorSetupError, match="Open the camera"):
        cam.learn_empty_track()


def test_video_test_by_color_counts_and_has_no_tag_size():
    report = analyze_frames(pass_frames(fps=240, count=160), LINE, 25, detector=detector())
    assert report["passes_counted"] == 1
    p = report["passes"][0]
    assert p["tag_id"] == 3 and p["read_pct"] == 100
    assert p["tag_px"] is None and p["fastest_read_m_s"] is None


# ----- CC-19: one pass, one car ------------------------------------------------

from camera.color_id import SamePassFilter  # noqa: E402
from camera.line_crossing import LineCrossing  # noqa: E402
from race_engine import CrossingEvent, Origin  # noqa: E402


def crossing(tag, t, frames, along=0.5):
    return LineCrossing(CrossingEvent(tag_id=tag, time=t, origin=Origin.CAMERA), frames_seen=frames, along=along)


def test_one_car_named_twice_keeps_the_better_reading():
    # Seen live on 2026-11-30: VER at 51.33 and NOR at 51.36 from the McLaren alone.
    f = SamePassFilter()
    assert f.update([crossing(3, 51.33, 2)], 51.33) == []
    assert f.update([crossing(4, 51.36, 9)], 51.36) == []  # held: a better reading may still come
    out = f.update([], 51.70)
    assert [(c.event.tag_id, c.event.time) for c in out] == [(4, 51.36)]
    # The first reading wins a tie, and nothing is left behind.
    f.update([crossing(3, 60.0, 5), crossing(4, 60.1, 5)], 60.1)
    assert [c.event.tag_id for c in f.update([], 61)] == [3]
    assert f.flush() == []


def test_two_cars_side_by_side_or_apart_both_count():
    f = SamePassFilter()
    got = f.update([crossing(3, 10.0, 5, along=0.3), crossing(4, 10.05, 5, along=0.7)], 10.05)  # side by side
    got += f.update([crossing(3, 20.0, 5)], 20.0)
    got += f.update([crossing(4, 20.5, 5)], 20.5)  # same place, half a second later
    got += f.update([], 30) + f.flush()
    assert sorted((c.event.tag_id, c.event.time) for c in got) == [(3, 10.0), (3, 20.0), (4, 10.05), (4, 20.5)]


def test_live_camera_reports_one_car_per_pass():
    clock = FakeClock(start=0.0)
    cam = color_camera(clock)
    events = []
    cam.start(events.append)
    # The pass is read as VER in the first frames and as NOR in the last ones.
    for k in range(16):
        t = 10 + k / 24
        y = 650 - 900 * (t - 10)
        frame = red_bull(carpet(), (640, y)) if k < 9 else mclaren(carpet(), (640, y))
        cam.process_frame(frame, t)
    for k in range(10):  # the track stays empty while the held crossing is decided
        cam.process_frame(carpet(), 11 + k / 24)
    assert len(events) == 1
