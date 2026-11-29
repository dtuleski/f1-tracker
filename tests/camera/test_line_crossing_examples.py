"""Example-based tests for the Line Crossing Detector (CR-22 to CR-29)."""

import pytest

from camera.geometry import Line
from camera.line_crossing import LineCrossingDetector, TagDetection

LINE = Line(0, 400, 1280, 400, direction=1)


def det(tag, x, y, t):
    return TagDetection(tag_id=tag, center=(x, y), corners=(), frame_time=t)


def run(detector, observations):
    out = []
    for obs in observations:
        out += detector.update(obs)
    return out


def test_worked_example():
    d = LineCrossingDetector(LINE)
    out = run(d, [[det(3, 600, 380, 10.000)], [det(3, 600, 400, 10.010)], [det(3, 600, 420, 10.020)]])
    assert len(out) == 1
    assert out[0].event.tag_id == 3
    assert out[0].event.time == pytest.approx(10.010)


def test_missed_frame_on_the_line_interpolates_the_same_time():
    d = LineCrossingDetector(LINE)
    out = run(d, [[det(3, 600, 380, 10.000)], [det(3, 600, 420, 10.020)]])
    assert out[0].event.time == pytest.approx(10.010)


def test_once_per_pass():
    d = LineCrossingDetector(LINE)
    path = [[det(3, 600, y, 10 + i * 0.01)] for i, y in enumerate(range(300, 520, 10))]
    assert len(run(d, path)) == 1


def test_reverse_direction_is_not_a_crossing():
    d = LineCrossingDetector(LINE)
    assert run(d, [[det(3, 600, 420, 10.0)], [det(3, 600, 380, 10.01)]]) == []


def test_gap_resets_track():
    d = LineCrossingDetector(LINE)
    assert run(d, [[det(3, 600, 380, 10.0)], [det(3, 600, 420, 11.6)]]) == []


def test_unread_for_one_second_mid_pass_still_counts():
    # Seen on the iPhone at 24 fps: a small tag went unread for up to 1 s while moving.
    d = LineCrossingDetector(LINE)
    out = run(d, [[det(3, 600, 380, 10.0)], [det(3, 600, 420, 11.0)]])
    assert len(out) == 1
    assert out[0].event.time == pytest.approx(10.5)


def test_outside_segment_is_ignored():
    d = LineCrossingDetector(Line(400, 400, 800, 400))
    assert run(d, [[det(3, 100, 380, 10.0)], [det(3, 100, 420, 10.01)]]) == []


def test_jitter_inside_band_is_not_a_crossing():
    d = LineCrossingDetector(LINE)
    path = [[det(3, 600, 400 + (2 if i % 2 else -2), 10 + i * 0.01)] for i in range(20)]
    assert run(d, path) == []


def test_two_tags_side_by_side_each_cross():
    d = LineCrossingDetector(LINE)
    out = run(d, [[det(1, 500, 380, 10.0), det(2, 700, 385, 10.0)], [det(1, 500, 420, 10.01), det(2, 700, 425, 10.01)]])
    assert sorted(c.event.tag_id for c in out) == [1, 2]


def test_duplicate_in_frame_uses_closest_to_last_position():
    d = LineCrossingDetector(LINE)
    out = run(d, [[det(3, 600, 380, 10.0)], [det(3, 600, 420, 10.01), det(3, 100, 300, 10.01)]])
    assert len(out) == 1 and out[0].event.time == pytest.approx(10.005)


def test_frames_seen_in_pass():
    d = LineCrossingDetector(LINE)
    path = [[det(3, 600, 340 + 10 * i, 10 + i * 0.01)] for i in range(8)]  # y=410 (8th frame) is past the band
    out = run(d, path)
    assert out[0].frames_seen == 8


def test_no_line_no_crossings():
    d = LineCrossingDetector(None)
    assert d.update([det(3, 600, 380, 10.0)]) == []
