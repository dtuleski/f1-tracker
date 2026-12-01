"""Property-based tests for the light gate (LG-03, LG-04, LG-10)."""

from color_helpers import carpet, mclaren, red_bull
from hypothesis import given, settings
from hypothesis import strategies as st

from camera.color_id import empty_track_image
from camera.geometry import Line
from camera.light_gate import LightGate, learn_look

LINE = Line(100, 360, 1180, 360, -1)
EMPTY = empty_track_image(carpet())
BOX = (580, 250, 700, 470)
CARS = [(4, learn_look(mclaren(carpet(), (640, 360)), BOX, EMPTY, LINE)), (3, learn_look(red_bull(carpet(), (640, 360)), BOX, EMPTY, LINE))]


@settings(max_examples=12, deadline=None)  # each example renders a whole pass of full frames
@given(
    car=st.sampled_from([(4, mclaren), (3, red_bull)]),
    x=st.integers(min_value=180, max_value=1100),
    speed=st.floats(min_value=600, max_value=2400),
    fps=st.sampled_from([24.0, 30.0, 60.0]),
)
def test_any_single_pass_is_one_crossing_with_the_right_name_and_time(car, x, speed, fps):
    tag, draw = car
    gate = LightGate(lambda: CARS, empty_track=lambda: EMPTY)
    out, t, k = [], 10.0, 0
    start_y = 720 + 100
    while True:
        y = start_y - speed * k / fps
        if y < -120:
            break
        out += gate.update(draw(carpet(), (x, y)), t, LINE)
        t += 1 / fps
        k += 1
    empty_frame = carpet()
    for _ in range(int(0.4 * fps)):  # long enough for the pass to be over
        out += gate.update(empty_frame, t, LINE)
        t += 1 / fps
    out += gate.flush()
    assert [c.event.tag_id for c in out] == [tag]
    nose_on_line = 10.0 + (start_y - 90 - 360) / speed
    assert abs(out[0].event.time - nose_on_line) <= 1 / fps + 1e-6
