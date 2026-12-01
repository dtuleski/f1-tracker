"""Example-based tests for the light gate (LG-01 to LG-12)."""

import numpy as np
import pytest
from color_helpers import H, W, carpet, lamp, mclaren, red_bull

from camera.camera_source import CameraSource
from camera.color_id import ColorSetupError, empty_track_image
from camera.geometry import Line
from camera.light_gate import LightGate, check_looks, learn_look
from camera.settings import CameraSettings
from race_engine import FakeClock

LINE = Line(100, 360, 1180, 360, -1)  # left to right across the middle; cars drive up the image
EMPTY = empty_track_image(carpet())
CAR_BOX = (580, 250, 700, 470)  # around a car standing at (640, 360)
NOR = learn_look(mclaren(carpet(), (640, 360)), CAR_BOX, EMPTY, LINE)
VER = learn_look(red_bull(carpet(), (640, 360)), CAR_BOX, EMPTY, LINE)
CARS = [(4, NOR), (3, VER)]
FPS = 24.0


def gate(cars=CARS, empty=EMPTY):
    return LightGate(lambda: cars, empty_track=lambda: empty)


def drive(g, scenes, line=LINE, t0=10.0):
    """Feed frames; ``scenes`` yields a frame per step. Returns (time, tag) of every crossing."""
    out = []
    t = t0
    for frame in scenes:
        out += [(c.event.time, c.event.tag_id) for c in g.update(frame, t, line)]
        t += 1 / FPS
    out += [(c.event.time, c.event.tag_id) for c in g.flush()]
    return out


def pass_of(draw, x=640, speed=900.0, start_y=700.0, frames=24, background=carpet):
    """A car driving up the image; its nose (front wing) is 90 px ahead of its centre."""
    for k in range(frames):
        yield draw(background(), (x, start_y - speed * k / FPS))
    for _ in range(12):  # the track stays empty while the pass is decided
        yield background()


def nose_time(speed=900.0, start_y=700.0, t0=10.0):
    return t0 + (start_y - 90 - 360) / speed  # nose at y = 360


def test_learning_a_whole_car():
    assert NOR.pixels > 3000 and VER.pixels > 3000  # the Red Bull's dark navy counts too
    assert 120 < NOR.length < 145  # a 180 px car at 1280 wide is 135 px at 960 wide
    with pytest.raises(ColorSetupError, match="Nothing in the box"):
        learn_look(carpet(), CAR_BOX, EMPTY, LINE)
    with pytest.raises(ColorSetupError, match="empty track first"):
        learn_look(mclaren(carpet(), (640, 360)), CAR_BOX, None, LINE)
    with pytest.raises(ColorSetupError, match="line first"):
        learn_look(mclaren(carpet(), (640, 360)), CAR_BOX, EMPTY, None)


def test_one_pass_is_one_crossing_timed_at_the_nose():
    got = drive(gate(), pass_of(red_bull))
    assert len(got) == 1 and got[0][1] == 3
    assert got[0][0] == pytest.approx(nose_time(), abs=1 / FPS)


def test_each_car_is_named_from_its_whole_look():
    got = drive(gate(), list(pass_of(mclaren)) + list(pass_of(red_bull)))
    assert [tag for _, tag in got] == [4, 3]


def test_driving_backwards_is_not_a_crossing():
    assert drive(gate(), pass_of(red_bull, speed=-900, start_y=100)) == []


def test_two_cars_side_by_side_both_count():
    def both(frame, centre):
        x, y = centre
        return red_bull(mclaren(frame, (x - 150, y)), (x + 150, y))

    got = drive(gate(), pass_of(both))
    assert sorted(tag for _, tag in got) == [3, 4]


def test_two_cars_nose_to_tail_both_count_front_first():
    def nose_to_tail(frame, centre):
        x, y = centre
        return red_bull(mclaren(frame, (x, y)), (x, y + 185))  # the Red Bull right behind the McLaren

    got = drive(gate(), pass_of(nose_to_tail, start_y=700, frames=32))
    assert [tag for _, tag in got] == [4, 3]
    assert got[1][0] > got[0][0]


def test_something_that_looks_like_neither_car_is_ignored():
    def green_box(frame, centre):
        x, y = int(centre[0]), int(centre[1])
        frame[y - 90 : y + 90, x - 35 : x + 35] = (40, 200, 40)
        return frame

    assert drive(gate(), pass_of(green_box)) == []


def test_lingering_at_the_line_is_ignored():
    # Hands or a crash: something sits across the line for 3 s, then leaves.
    scenes = [red_bull(carpet(), (640, 380 - k)) for k in range(int(3 * FPS))] + [carpet()] * 12
    assert drive(gate(), scenes) == []


def test_lamp_on_the_line_is_not_a_car_but_a_car_in_its_light_is():
    lit = lambda: lamp(carpet(), (640, 360))  # noqa: E731
    g = gate(empty=empty_track_image(lit()))
    assert drive(g, [lit()] * 30) == []
    got = drive(g, pass_of(mclaren, background=lit))
    assert [tag for _, tag in got] == [4]


def test_needs_a_matching_empty_track():
    g = gate(empty=None)
    assert drive(g, pass_of(red_bull)) == [] and "empty track" in g.warning
    g = gate(empty=empty_track_image(carpet()[:, :640]))
    assert drive(g, pass_of(red_bull)) == [] and "take the empty track again" in g.warning
    g = gate()
    assert g.update(np.zeros((H, W), np.uint8), 1.0, LINE) == [] and "black-and-white" in g.warning


def test_seen_names_the_cars_in_view():
    g = gate()
    g.update(red_bull(mclaren(carpet(), (400, 360)), (900, 360)), 1.0, LINE)
    assert sorted(d.tag_id for d in g.seen) == [3, 4]


def test_check_looks_rules():
    check_looks([("NOR", NOR), ("VER", VER)])
    with pytest.raises(ColorSetupError, match="Teach NOR"):
        check_looks([("NOR", None), ("VER", VER)])
    with pytest.raises(ColorSetupError, match="NOR and PIA look alike"):
        check_looks([("NOR", NOR), ("PIA", NOR)])


def test_settings_accept_the_gate_mode():
    assert CameraSettings.from_dict(CameraSettings(id_mode="gate").validate().to_dict()).id_mode == "gate"


def test_live_camera_in_gate_mode_reports_the_crossing():
    settings = CameraSettings(line_start=(100 / W, 0.5), line_end=(1180 / W, 0.5), direction=-1, id_mode="gate")
    cam = CameraSource(FakeClock(start=0.0), settings=lambda: settings, gate_cars=lambda: CARS, empty_track=lambda: EMPTY)
    cam.configure(settings)
    events = []
    cam.start(events.append)
    t = 10.0
    for frame in pass_of(mclaren):
        cam.process_frame(frame, t)
        t += 1 / FPS
    assert [e.tag_id for e in events] == [4]
    assert events[0].time == pytest.approx(nose_time(), abs=1 / FPS)
    assert cam.camera_status()["id_mode"] == "gate" and cam.preview_jpeg()[:2] == b"\xff\xd8"


def test_two_cars_touching_side_by_side_both_count():
    # Seen live: wheels touching, the two cars joined into one shape and were named once.
    def touching(frame, centre):
        x, y = centre
        return red_bull(mclaren(frame, (x - 36, y)), (x + 36, y))  # wings 70 px wide: they touch

    got = drive(gate(), pass_of(touching))
    assert sorted(tag for _, tag in got) == [3, 4]
    g = gate()
    g.update(red_bull(mclaren(carpet(), (604, 360)), (676, 360)), 1.0, LINE)
    assert sorted(d.tag_id for d in g.seen) == [3, 4]


def test_learned_width_and_old_looks_without_it():
    assert 45 < NOR.width < 60  # 70 px wide at 1280 is 52 px at 960
    old = {k: v for k, v in NOR.to_dict().items() if k != "width"}
    from camera.light_gate import CarLook
    assert CarLook.from_dict(old).side_width == pytest.approx(0.4 * NOR.length)


def test_two_cars_pressed_together_without_a_gap_both_count():
    # Bodies touching, wings overlapping: no narrow gap, but two cars wide with two different looks.
    g = gate()
    g.update(red_bull(mclaren(carpet(), (612, 360)), (668, 360)), 1.0, LINE)
    assert sorted(d.tag_id for d in g.seen) == [3, 4]


def test_one_car_seen_wide_stays_one():
    g = gate()
    smeared = carpet()
    for dx in range(0, 60, 4):  # a car smeared sideways, about two widths wide
        smeared = red_bull(smeared, (610 + dx, 360))
    g.update(smeared, 1.0, LINE)
    assert [d.tag_id for d in g.seen] == [3]
