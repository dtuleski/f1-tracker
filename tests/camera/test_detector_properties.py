"""Property-based round-trip tests: render a tag, detect it (TP-C5), settings (TP-C6)."""

from camera_helpers import blank, place
from hypothesis import given, settings
from hypothesis import strategies as st

from camera.detector import TagDetector
from camera.settings import CameraSettings

DETECTOR = TagDetector()


@settings(max_examples=100)
@given(st.integers(0, 34), st.integers(30, 80), st.floats(100, 1180), st.floats(100, 700))
def test_rendered_tag_is_detected_with_its_id(tag_id, size, x, y):
    frame = place(blank(), tag_id, (x, y), size_px=size)
    assert [d.tag_id for d in DETECTOR.detect(frame, 0.0)] == [tag_id]


points = st.tuples(st.floats(0, 1), st.floats(0, 1))


@given(
    st.builds(
        CameraSettings,
        device_index=st.integers(0, 9),
        line_start=points,
        line_end=points,
        direction=st.sampled_from([1, -1]),
        roi_margin_px=st.integers(40, 400),
        tag_size_mm=st.floats(10, 25),
    )
)
def test_camera_settings_round_trip(s):
    assert CameraSettings.from_dict(s.to_dict()) == s
