"""Line Crossing Detector (CR-22 to CR-29).

Follows each tag across frames and reports a crossing when it passes the
start/finish line in race direction, once per pass, with the time
interpolated to the moment it was on the line.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable, Optional

from race_engine import CrossingEvent, Origin

from .geometry import Line

BAND_PX = 3.0
MAX_GAP_S = 1.5  # tags on small or blurred images can go unread for a second mid-pass


class Side(str, Enum):
    NEGATIVE = "negative"
    POSITIVE = "positive"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class TagDetection:
    tag_id: int
    center: tuple[float, float]
    corners: tuple[tuple[float, float], ...]
    frame_time: float


@dataclass(frozen=True)
class LineCrossing:
    event: CrossingEvent
    frames_seen: int
    along: Optional[float] = None  # where on the line it crossed: 0 at the start, 1 at the end


@dataclass
class _Track:
    side: Side
    last_time: float
    last_center: tuple[float, float]
    last_nonpos: Optional[tuple[float, float]] = None  # (time, distance) with distance <= 0
    first_pos: Optional[tuple[float, float]] = None  # first (time, distance > 0) after last_nonpos
    frames: int = 0


def _side_of(distance: float, band: float, current: Side) -> Side:
    if distance <= -band:
        return Side.NEGATIVE
    if distance >= band:
        return Side.POSITIVE
    return current


@dataclass
class LineCrossingDetector:
    line: Optional[Line] = None
    band: float = BAND_PX
    max_gap: float = MAX_GAP_S
    _tracks: dict[int, _Track] = field(default_factory=dict)

    def configure(self, line: Optional[Line]) -> None:
        self.line = line
        self._tracks.clear()

    def _pick(self, tag_id: int, candidates: list[TagDetection]) -> TagDetection:
        """CR-27: closest to the tag's last position when found twice in a frame."""
        track = self._tracks.get(tag_id)
        if track is None or len(candidates) == 1:
            return candidates[0]
        lx, ly = track.last_center
        return min(candidates, key=lambda d: math.hypot(d.center[0] - lx, d.center[1] - ly))

    def update(self, detections: Iterable[TagDetection]) -> list[LineCrossing]:
        if self.line is None:
            return []
        by_tag: dict[int, list[TagDetection]] = {}
        for d in detections:
            if self.line.within_extent(*d.center):  # CR-21
                by_tag.setdefault(d.tag_id, []).append(d)

        crossings: list[LineCrossing] = []
        for tag_id, candidates in by_tag.items():
            det = self._pick(tag_id, candidates)
            t = det.frame_time
            dist = self.line.signed_distance(*det.center)
            track = self._tracks.get(tag_id)
            if track is None or t - track.last_time > self.max_gap:  # CR-25
                track = _Track(side=_side_of(dist, self.band, Side.UNKNOWN), last_time=t, last_center=det.center)
                track.last_nonpos = (t, dist) if dist <= 0 else None
                track.frames = 1
                self._tracks[tag_id] = track
                continue

            track.frames += 1
            if dist <= 0:
                track.last_nonpos, track.first_pos = (t, dist), None
            elif track.first_pos is None:
                track.first_pos = (t, dist)

            new_side = _side_of(dist, self.band, track.side)
            if track.side is Side.NEGATIVE and new_side is Side.POSITIVE:  # CR-23
                crossings.append(
                    LineCrossing(self._event(tag_id, track, t), frames_seen=track.frames, along=self.line.projection(*det.center))
                )
                track.frames = 0
            track.side = new_side
            track.last_time = t
            track.last_center = det.center
        return crossings

    @staticmethod
    def _event(tag_id: int, track: _Track, t: float) -> CrossingEvent:
        """CR-24: time when the distance was zero."""
        if track.last_nonpos is None or track.first_pos is None:
            return CrossingEvent(tag_id=tag_id, time=t, origin=Origin.CAMERA)
        (t1, d1), (t2, d2) = track.last_nonpos, track.first_pos
        crossing_time = t1 + (t2 - t1) * (-d1) / (d2 - d1)
        return CrossingEvent(tag_id=tag_id, time=crossing_time, origin=Origin.CAMERA)
