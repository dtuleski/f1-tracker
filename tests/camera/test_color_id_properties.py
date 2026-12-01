"""Property-based tests for color identification (CC-04 to CC-07)."""

from color_helpers import H, W, carpet, mclaren, red_bull
from hypothesis import given
from hypothesis import strategies as st

from camera.color_id import ColorDetector, learn_profile

CARS = [(1, learn_profile(mclaren(carpet(), (640, 360)), (590, 260, 690, 460))), (3, learn_profile(red_bull(carpet(), (640, 360)), (590, 260, 690, 460)))]


@st.composite
def two_cars_apart(draw):
    """Both cars fully in view, side by side or one ahead, never closer than 150 px across."""
    x1 = draw(st.integers(min_value=60, max_value=W - 60))
    x2 = draw(st.integers(min_value=60, max_value=W - 60).filter(lambda x: abs(x - x1) >= 150))
    y1 = draw(st.integers(min_value=100, max_value=H - 100))
    y2 = draw(st.integers(min_value=100, max_value=H - 100))
    return (x1, y1), (x2, y2)


@given(two_cars_apart())
def test_each_car_found_once_near_where_it_is(positions):
    nor, ver = positions
    frame = red_bull(mclaren(carpet(), nor), ver)
    dets = ColorDetector(lambda: CARS).detect(frame, 1.0)
    tags = [d.tag_id for d in dets]
    assert sorted(tags) == [1, 3]  # each car once, never a ghost of the other
    where = {d.tag_id: d.center for d in dets}
    for tag, (x, y) in ((1, nor), (3, ver)):
        cx, cy = where[tag]
        assert abs(cx - x) <= 45 and abs(cy - y) <= 60
