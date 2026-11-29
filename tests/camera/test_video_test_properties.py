"""Property-based tests for the video test pass report (VR-04, VR-05, VR-07)."""

from hypothesis import given
from hypothesis import strategies as st

from camera.geometry import Line
from camera.line_crossing import LineCrossingDetector, TagDetection
from camera.video_test import PassTracker

LINE = Line(0, 400, 1280, 400, direction=1)


def square(cx, cy, side=35.0):
    h = side / 2
    return ((cx - h, cy - h), (cx + h, cy - h), (cx + h, cy + h), (cx - h, cy + h))


@st.composite
def reads(draw):
    """A tag moving up or down through the line with frames dropped at random, sometimes a long pause."""
    fps = draw(st.sampled_from([24.0, 120.0, 240.0]))
    speed = draw(st.floats(min_value=-3000, max_value=3000).filter(lambda v: abs(v) > 50))
    count = draw(st.integers(min_value=1, max_value=200))
    kept = draw(st.lists(st.booleans(), min_size=count, max_size=count))
    pause_at = draw(st.integers(min_value=0, max_value=count))
    pause_s = draw(st.sampled_from([0.0, 0.5, 2.0]))
    y0 = 400 - speed * count / fps / 2
    frames = []
    for i in range(count):
        t = i / fps + (pause_s if i >= pause_at else 0.0)
        y = y0 + speed * i / fps
        dets = [TagDetection(3, (640.0, y), square(640.0, y), t)] if kept[i] else []
        frames.append((i, t, dets))
    return frames


@given(reads())
def test_report_invariants(frames):
    tracker = PassTracker(tag_size_mm=25)
    crossings = LineCrossingDetector(LINE)
    counted_events = 0
    for index, _, dets in frames:
        found = crossings.update(dets)
        counted_events += len(found)
        tracker.update(index, dets, [(c.event.tag_id, c.event.time) for c in found])
    passes = tracker.reports()
    total_reads = sum(len(d) for _, _, d in frames)
    assert sum(p["frames_read"] for p in passes) == total_reads
    assert [p["start_s"] for p in passes] == sorted(p["start_s"] for p in passes)
    for p in passes:
        assert 1 <= p["frames_read"] <= p["frames_spanned"]
        assert 0 <= p["longest_gap_frames"] <= p["frames_spanned"] - p["frames_read"]
        assert 0 <= p["read_pct"] <= 100
        if p["counted"]:
            assert p["start_s"] - 1e-6 <= p["crossing_s"] <= p["end_s"] + 1e-6
        if p["fastest_read_m_s"] is not None:
            assert p["fastest_read_m_s"] >= 0
    # Every crossing the live detector reports appears in exactly one pass.
    assert sum(p["counted"] for p in passes) == counted_events
