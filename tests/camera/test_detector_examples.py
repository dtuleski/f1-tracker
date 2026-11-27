"""Example-based tests for the tag detector (CR-12, CR-13, US-4)."""

import numpy as np
import pytest
from camera_helpers import blank, place

from camera.detector import TagDetector, to_gray
from camera.tags import check_tag_id, render_tag, tag_bits


def test_detects_tag_and_center():
    frame = place(blank(), 4, (640, 400))
    [d] = TagDetector().detect(frame, 1.0)
    assert d.tag_id == 4
    assert d.center == pytest.approx((640, 400), abs=1.5)
    assert d.frame_time == 1.0


def test_side_by_side_tags_both_found():
    frame = place(place(blank(), 1, (600, 400)), 2, (660, 400))
    found = sorted(d.tag_id for d in TagDetector().detect(frame, 1.0))
    assert found == [1, 2]


def test_search_box_limits_detection_and_keeps_full_frame_coordinates():
    frame = place(place(blank(), 1, (200, 100)), 2, (640, 400))
    found = TagDetector().detect(frame, 1.0, box=(400, 250, 900, 550))
    assert [d.tag_id for d in found] == [2]
    assert found[0].center == pytest.approx((640, 400), abs=1.5)


def test_color_frames_are_converted():
    gray = place(blank(), 5, (640, 400))
    color = np.dstack([gray, gray, gray])
    assert to_gray(color).shape == gray.shape
    assert [d.tag_id for d in TagDetector().detect(to_gray(color), 0.0)] == [5]


def test_tag_patterns():
    bits = tag_bits(0)
    assert bits.shape == (7, 7)
    assert not bits[0].any() and not bits[-1].any()  # black border
    assert render_tag(0, 35).shape == (45, 45)  # 35 px plus a 5 px white border each side
    with pytest.raises(ValueError):
        check_tag_id(35)
