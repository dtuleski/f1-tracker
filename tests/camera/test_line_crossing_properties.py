"""Property-based tests for line crossing (TP-C1 to TP-C4)."""

import math

from hypothesis import given
from hypothesis import strategies as st

from camera.geometry import Line
from camera.line_crossing import BAND_PX, LineCrossingDetector, TagDetection


@st.composite
def lines(draw):
    ax = draw(st.floats(0, 1280))
    ay = draw(st.floats(0, 800))
    phi = draw(st.floats(0, 2 * math.pi))
    length = draw(st.floats(900, 1500))
    direction = draw(st.sampled_from([1, -1]))
    return Line(ax, ay, ax + length * math.cos(phi), ay + length * math.sin(phi), direction)


@st.composite
def straight_passes(draw):
    """Line, list of (time, x, y) for a tag moving straight across it, and the true crossing time."""
    line = draw(lines())
    angle = math.radians(draw(st.floats(-35, 35)))  # keeps the whole pass inside the segment extent
    speed = draw(st.floats(100, 2000))  # px/s
    fps = draw(st.floats(30, 120))
    along = draw(st.floats(0.3, 0.7))
    t0 = draw(st.floats(0, 1000))
    nx, ny = line.normal()
    tx, ty = -ny, nx  # along the line
    vx = speed * (math.cos(angle) * nx + math.sin(angle) * tx)
    vy = speed * (math.cos(angle) * ny + math.sin(angle) * ty)
    step = speed / fps
    start = BAND_PX + 3 * step + 5  # seen on both sides beyond the band
    ox = line.ax + along * (line.bx - line.ax)
    oy = line.ay + along * (line.by - line.ay)
    normal_speed = speed * math.cos(angle)
    t_cross = t0 + start / normal_speed
    # Start behind the line by `start`, so the tag reaches the line at t_cross.
    px, py = ox - vx * (t_cross - t0), oy - vy * (t_cross - t0)
    frames = []
    k = 0
    while True:
        t = t0 + k / fps
        x, y = px + vx * (t - t0), py + vy * (t - t0)
        frames.append((t, x, y))
        if line.signed_distance(x, y) > start:
            break
        k += 1
    return line, frames, t_cross


def feed(line, frames, tag=7):
    d = LineCrossingDetector(line)
    out = []
    for t, x, y in frames:
        out += d.update([TagDetection(tag_id=tag, center=(x, y), corners=(), frame_time=t)])
    return out


@given(straight_passes())
def test_straight_pass_gives_exactly_one_crossing_at_the_right_time(case):
    # TP-C1
    line, frames, t_cross = case
    out = feed(line, frames)
    assert len(out) == 1
    assert math.isclose(out[0].event.time, t_cross, abs_tol=1e-6)


@given(straight_passes())
def test_reverse_pass_gives_no_crossing(case):
    # TP-C2
    line, frames, _ = case
    times = [t for t, _, _ in frames]
    positions = [(x, y) for _, x, y in reversed(frames)]
    assert feed(line, [(t, x, y) for t, (x, y) in zip(times, positions)]) == []


@given(straight_passes(), st.floats(1.3, 3.0))
def test_pass_outside_segment_gives_no_crossing(case, shift):
    # TP-C2
    line, frames, _ = case
    dx, dy = (line.bx - line.ax) * shift, (line.by - line.ay) * shift
    assert feed(line, [(t, x + dx, y + dy) for t, x, y in frames]) == []


def _model_crossings(distances, band):
    side, count = "unknown", 0
    for d in distances:
        new = "neg" if d <= -band else "pos" if d >= band else side
        if side == "neg" and new == "pos":
            count += 1
        side = new
    return count


# Distances exactly on the band edge are avoided: pixel rounding decides them either way.
off_edge = st.floats(-40, 40).filter(lambda d: abs(abs(d) - BAND_PX) > 1e-6)


@given(lines(), st.lists(off_edge, min_size=1, max_size=200))
def test_crossings_match_side_changes(line, distances):
    # TP-C3: crossings equal NEGATIVE-to-POSITIVE changes beyond the band.
    nx, ny = line.normal()
    mx, my = (line.ax + line.bx) / 2, (line.ay + line.by) / 2
    frames = [(10 + i * 0.01, mx + nx * d, my + ny * d) for i, d in enumerate(distances)]
    assert len(feed(line, frames)) == _model_crossings(distances, BAND_PX)


@given(lines(), st.lists(st.floats(-2.9, 2.9), min_size=1, max_size=100))
def test_jitter_inside_band_gives_none(line, distances):
    nx, ny = line.normal()
    mx, my = (line.ax + line.bx) / 2, (line.ay + line.by) / 2
    assert feed(line, [(10 + i * 0.01, mx + nx * d, my + ny * d) for i, d in enumerate(distances)]) == []


@given(lines(), st.floats(-2000, 3000), st.floats(-2000, 3000))
def test_direction_flips_distance(line, x, y):
    # TP-C4
    flipped = Line(line.ax, line.ay, line.bx, line.by, -line.direction)
    swapped = Line(line.bx, line.by, line.ax, line.ay, -line.direction)
    assert math.isclose(flipped.signed_distance(x, y), -line.signed_distance(x, y), abs_tol=1e-6)
    assert math.isclose(swapped.signed_distance(x, y), line.signed_distance(x, y), abs_tol=1e-6)
