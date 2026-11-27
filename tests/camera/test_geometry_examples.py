"""Example-based tests for line geometry (CR-13, CR-20, CR-21)."""

import pytest

from camera.geometry import Line, line_from_settings, search_box
from camera.settings import CameraSettings, CameraSettingsError


def test_signed_distance_and_direction():
    line = Line(0, 400, 1280, 400, direction=1)
    assert line.signed_distance(600, 420) == pytest.approx(20)
    assert line.signed_distance(600, 380) == pytest.approx(-20)
    flipped = Line(0, 400, 1280, 400, direction=-1)
    assert flipped.signed_distance(600, 420) == pytest.approx(-20)


def test_extent_is_segment_plus_ten_percent():
    line = Line(100, 400, 1100, 400)
    assert line.within_extent(50, 400)  # 5% before A
    assert not line.within_extent(-50, 400)  # 15% before A
    assert line.within_extent(1150, 400)


def test_search_box_is_clipped():
    line = Line(100, 400, 1100, 420)
    assert search_box(line, 150, 1280, 800) == (0, 250, 1250, 570)
    assert search_box(None, 150, 1280, 800) == (0, 0, 1280, 800)


def test_line_from_saved_fractions():
    s = CameraSettings(line_start=(0.0, 0.5), line_end=(1.0, 0.5), direction=-1)
    line = line_from_settings(s, 1280, 800)
    assert (line.ax, line.ay, line.bx, line.by, line.direction) == (0, 400, 1280, 400, -1)
    assert line_from_settings(CameraSettings(), 1280, 800) is None


@pytest.mark.parametrize(
    "settings, message",
    [
        (CameraSettings(line_start=(0.5, 0.5), line_end=(0.51, 0.5)), "too short"),
        (CameraSettings(line_start=(0.5, 0.5)), "both ends"),
        (CameraSettings(line_start=(1.5, 0.5), line_end=(0.1, 0.5)), "inside"),
        (CameraSettings(roi_margin_px=10), "margin"),
        (CameraSettings(direction=2), "Direction"),
        (CameraSettings(tag_size_mm=40), "Tag size"),
    ],
)
def test_invalid_settings(settings, message):
    with pytest.raises(CameraSettingsError, match=message):
        settings.validate()
