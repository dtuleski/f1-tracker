"""Slow-motion video test (VT-01 to VT-10, VR-01 to VR-08).

Runs a video through the same tag detector and line crossing detector as the
live camera and reports, per pass, how well the tag was read. Nothing here
talks to a session: crossings only end up in the report.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Iterator, Optional

import cv2
import numpy as np

from .color_id import ColorDetector, SamePassFilter
from .light_gate import LightGate
from .detector import TagDetector, to_gray
from .geometry import Line
from .line_crossing import MAX_GAP_S, LineCrossingDetector, TagDetection

MIN_SLOW_MOTION_FPS = 100.0
ALLOWED_SUFFIXES = (".mov", ".mp4", ".m4v")
SPEED_WINDOW_S = 0.02  # VR-07


class VideoTestError(Exception):
    """The video can't be used. The message is shown to the user."""


@dataclass(frozen=True)
class VideoInfo:
    width: int
    height: int
    fps: float
    frames: int
    duration_s: float

    @property
    def slow_motion(self) -> bool:
        return self.fps >= MIN_SLOW_MOTION_FPS

    def to_dict(self) -> dict:
        warning = ""
        if not self.slow_motion:
            warning = (
                f"This video is {self.fps:g} fps, so it looks like a normal-speed copy, not the slow-motion "
                "original. On the iPhone, open the video in Photos, tap Share, tap Options at the top, turn on "
                "All Photos Data, then AirDrop it again. The test still runs, but speeds and frame counts "
                "won't match slow motion."
            )
        return {
            "width": self.width,
            "height": self.height,
            "fps": round(self.fps, 2),
            "frames": self.frames,
            "duration_s": round(self.duration_s, 2),
            "slow_motion": self.slow_motion,
            "warning": warning,
        }


def _open(path: Path) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    if not cap.isOpened():
        cap.release()
        raise VideoTestError("This file can't be read as a video. Use the .MOV file from the iPhone.")
    return cap


def probe(path: Path) -> tuple[VideoInfo, np.ndarray]:
    """Size, frame rate and length of the video, and its first frame (VT-03, VR-08)."""
    cap = _open(path)
    try:
        ok, frame = cap.read()
        if not ok or frame is None:
            raise VideoTestError("This video has no frames that can be read.")
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        height, width = frame.shape[:2]
        duration = frames / fps if fps > 0 else 0.0
        return VideoInfo(width, height, fps, frames, duration), frame
    finally:
        cap.release()


def read_video(path: Path, fps: float) -> Iterator[tuple[float, np.ndarray]]:
    """(time in seconds, frame) for every frame (VR-03)."""
    cap = _open(path)
    try:
        index = 0
        last_t = -1.0
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                return
            t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
            if t <= last_t or (t == 0.0 and index > 0):
                t = index / fps if fps > 0 else last_t + 1e-3
            last_t = t
            index += 1
            yield t, frame
    finally:
        cap.release()


def _side_px(corners: tuple[tuple[float, float], ...]) -> float:
    if len(corners) < 4:
        return 0.0
    sides = [math.dist(corners[i], corners[(i + 1) % 4]) for i in range(4)]
    return sum(sides) / 4


@dataclass
class _Pass:
    tag_id: int
    first_index: int
    first_t: float
    last_index: int
    last_t: float
    reads: list[tuple[float, tuple[float, float]]] = field(default_factory=list)
    sizes: list[float] = field(default_factory=list)
    longest_gap: int = 0
    crossing_t: Optional[float] = None


class PassTracker:
    """Groups the reads of each tag into passes (VR-04 to VR-07)."""

    def __init__(self, tag_size_mm: float, max_gap: float = MAX_GAP_S) -> None:
        self.tag_size_mm = tag_size_mm
        self.max_gap = max_gap
        self._open: dict[int, _Pass] = {}
        self._closed: list[_Pass] = []

    def update(self, index: int, detections: Iterable[TagDetection], crossing_tags: Iterable[tuple[int, float]] = ()) -> None:
        for d in detections:
            p = self._open.get(d.tag_id)
            if p is not None and d.frame_time - p.last_t > self.max_gap:
                self._closed.append(p)
                p = None
            if p is None:
                p = _Pass(d.tag_id, index, d.frame_time, index, d.frame_time)
                self._open[d.tag_id] = p
            elif index > p.last_index:
                p.longest_gap = max(p.longest_gap, index - p.last_index - 1)
                p.last_index, p.last_t = index, d.frame_time
            else:
                continue  # same tag twice in one frame: keep the first
            p.reads.append((d.frame_time, d.center))
            size = _side_px(d.corners)
            if size > 0:
                p.sizes.append(size)
        for tag_id, t in crossing_tags:
            p = self._open.get(tag_id)
            if p is not None and p.crossing_t is None:
                p.crossing_t = t

    def reports(self) -> list[dict]:
        passes = sorted(self._closed + list(self._open.values()), key=lambda p: (p.first_t, p.tag_id))
        return [self._report(p) for p in passes]

    def _report(self, p: _Pass) -> dict:
        spanned = p.last_index - p.first_index + 1
        tag_px = statistics.median(p.sizes) if p.sizes else None
        return {
            "tag_id": p.tag_id,
            "start_s": round(p.first_t, 3),
            "end_s": round(p.last_t, 3),
            "counted": p.crossing_t is not None,
            "crossing_s": None if p.crossing_t is None else round(p.crossing_t, 3),
            "frames_read": len(p.reads),
            "frames_spanned": spanned,
            "read_pct": round(100 * len(p.reads) / spanned),
            "longest_gap_frames": p.longest_gap,
            "tag_px": None if tag_px is None else round(tag_px, 1),
            "fastest_read_m_s": self._fastest(p, tag_px),
        }

    def _fastest(self, p: _Pass, tag_px: Optional[float]) -> Optional[float]:
        if not tag_px or self.tag_size_mm <= 0:
            return None
        px_per_mm = tag_px / self.tag_size_mm
        best: Optional[float] = None
        j = 0
        for i, (ti, ci) in enumerate(p.reads):
            j = max(j, i + 1)
            while j < len(p.reads) and p.reads[j][0] - ti < SPEED_WINDOW_S:
                j += 1
            if j >= len(p.reads):
                break
            tj, cj = p.reads[j]
            speed = math.dist(ci, cj) / (tj - ti) / px_per_mm / 1000.0
            best = speed if best is None else max(best, speed)
        return None if best is None else round(best, 2)


def analyze_frames(
    frames: Iterable[tuple[float, np.ndarray]],
    line: Line,
    tag_size_mm: float,
    progress: Optional[Callable[[int], None]] = None,
    should_stop: Callable[[], bool] = lambda: False,
    detector: "Optional[TagDetector | ColorDetector | LightGate]" = None,
) -> dict:
    """Run every frame through the live detection code and report the passes (VR-01, VR-02, CC-10)."""
    detector = detector or TagDetector()
    by_color = isinstance(detector, ColorDetector)
    by_gate = isinstance(detector, LightGate)
    same_pass = SamePassFilter()
    crossings = LineCrossingDetector(line)
    tracker = PassTracker(tag_size_mm)
    count = 0
    tags_read: set[int] = set()
    for index, (t, frame) in enumerate(frames):
        if should_stop():
            break
        if by_gate:  # LG-12: the gate times and names cars itself
            found = detector.update(frame, t, line)
            detections = detector.seen
        elif by_color:
            detections = detector.detect(frame, t, line=line)
            found = crossings.update(detections)
        else:
            detections = detector.detect(to_gray(frame), t)
            found = crossings.update(detections)
        if by_color:
            found = same_pass.update(found, t)
        tracker.update(index, detections, [(c.event.tag_id, c.event.time) for c in found])
        tags_read.update(d.tag_id for d in detections)
        count = index + 1
        if progress is not None:
            progress(count)
    if by_color:
        tracker.update(count, [], [(c.event.tag_id, c.event.time) for c in same_pass.flush()])
    if by_gate:
        tracker.update(count, [], [(c.event.tag_id, c.event.time) for c in detector.flush()])
    passes = tracker.reports()
    return {
        "frames_processed": count,
        "tags_read": sorted(tags_read),
        "passes": passes,
        "passes_counted": sum(1 for p in passes if p["counted"]),
    }
