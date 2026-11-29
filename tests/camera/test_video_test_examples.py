"""Example-based tests for the slow-motion video test (VT-03, VT-04, VT-08, VR-01 to VR-08)."""

import cv2
import numpy as np
import pytest
from camera_helpers import HEIGHT, WIDTH, blank, pass_frames, place

from camera.geometry import Line
from camera.video_test import VideoTestError, analyze_frames, probe, read_video

LINE = Line(0, 400, WIDTH, 400, direction=1)  # cars move down the image


def only_pass(report):
    assert len(report["passes"]) == 1, report
    return report["passes"][0]


def test_full_pass_is_counted_and_read_in_every_frame():
    # 35 px tag printed at 25 mm -> 1.4 px/mm; 1000 px/s -> about 0.71 m/s.
    frames = list(pass_frames({3: 640}, y_start=300, speed_px_s=1000, fps=240, count=60))
    report = analyze_frames(frames, LINE, tag_size_mm=25)
    p = only_pass(report)
    assert p["tag_id"] == 3 and p["counted"]
    assert p["frames_read"] == p["frames_spanned"] == 60 and p["read_pct"] == 100
    assert p["longest_gap_frames"] == 0
    assert p["tag_px"] == pytest.approx(35, abs=1.5)
    assert p["fastest_read_m_s"] == pytest.approx(1000 / (p["tag_px"] / 25) / 1000, rel=0.05)
    assert p["start_s"] <= p["crossing_s"] <= p["end_s"]
    assert report["passes_counted"] == 1 and report["tags_read"] == [3]


def test_missed_frames_show_as_longest_gap_and_pass_still_counts():
    frames = list(pass_frames({3: 640}, y_start=300, speed_px_s=1000, fps=240, count=60))
    frames = [(t, blank() if 20 <= i < 30 else f) for i, (t, f) in enumerate(frames)]  # tag unreadable near the line
    p = only_pass(analyze_frames(frames, LINE, tag_size_mm=25))
    assert p["counted"]
    assert p["frames_read"] == 50 and p["frames_spanned"] == 60
    assert p["longest_gap_frames"] == 10


def test_pass_against_the_arrow_is_reported_but_not_counted():
    frames = list(pass_frames({3: 640}, y_start=500, speed_px_s=-1000, fps=240, count=60))
    p = only_pass(analyze_frames(frames, LINE, tag_size_mm=25))
    assert not p["counted"] and p["crossing_s"] is None and p["frames_read"] == 60


def test_two_passes_apart_are_two_rows_in_time_order():
    first = list(pass_frames({3: 640}, y_start=300, speed_px_s=1000, fps=240, count=60, t0=1.0))
    second = list(pass_frames({1: 400}, y_start=300, speed_px_s=1000, fps=240, count=60, t0=4.0))
    report = analyze_frames(first + second, LINE, tag_size_mm=25)
    assert [p["tag_id"] for p in report["passes"]] == [3, 1]
    assert report["passes_counted"] == 2


def test_single_read_has_no_speed():
    frame = place(blank(), 3, (640, 380))
    p = only_pass(analyze_frames([(0.0, frame)], LINE, tag_size_mm=25))
    assert p["fastest_read_m_s"] is None and p["frames_spanned"] == 1


def test_stop_ends_the_test_early():
    frames = pass_frames({3: 640}, y_start=300, speed_px_s=1000, fps=240, count=60)
    seen = []
    report = analyze_frames(frames, LINE, tag_size_mm=25, progress=seen.append, should_stop=lambda: len(seen) >= 5)
    assert report["frames_processed"] == 5


def write_video(path, fps, count, speed_px_s=600.0):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (WIDTH, HEIGHT), False)
    assert writer.isOpened()
    for k in range(count):
        frame = place(blank(), 3, (640, 300 + speed_px_s * k / fps), 50)
        writer.write(frame)
    writer.release()


def test_slow_motion_file_round_trip(tmp_path):
    path = tmp_path / "pass.mp4"
    write_video(path, fps=240, count=120)
    info, first = probe(path)
    assert (info.width, info.height, info.frames) == (WIDTH, HEIGHT, 120)
    assert info.fps == pytest.approx(240) and info.slow_motion and info.to_dict()["warning"] == ""
    assert first.shape[:2] == (HEIGHT, WIDTH)
    times = [t for t, _ in read_video(path, info.fps)]
    assert len(times) == 120 and times[1] - times[0] == pytest.approx(1 / 240, abs=1e-4)
    report = analyze_frames(read_video(path, info.fps), LINE, tag_size_mm=25)
    p = only_pass(report)
    assert p["counted"] and p["read_pct"] >= 95


def test_normal_speed_copy_gets_a_warning(tmp_path):
    path = tmp_path / "copy.mp4"
    write_video(path, fps=30, count=15)
    info, _ = probe(path)
    assert not info.slow_motion
    assert "All Photos Data" in info.to_dict()["warning"]


def test_file_that_is_not_a_video_is_refused(tmp_path):
    path = tmp_path / "notes.mov"
    path.write_bytes(b"this is not a video" * 100)
    with pytest.raises(VideoTestError):
        probe(path)
