"""Color identification (CC-01 to CC-12): find cars by their paint instead of AprilTags.

Each team with a built-in color has one or more HSV ranges, measured on the
iPhone slow-motion clip of 2026-11-29 (IMG_3374). A car is a blob of pixels in
any known team color; it is named after the team whose color makes up enough
of the blob. Each car found is reported as a TagDetection with that car's tag
ID, so the line crossing and session code work unchanged.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Iterable, Optional, Sequence

import cv2
import numpy as np

from .geometry import Line
from .line_crossing import TagDetection

HsvRange = tuple[tuple[int, int, int], tuple[int, int, int]]


@dataclass(frozen=True)
class TeamColor:
    name: str
    ranges: tuple[HsvRange, ...]
    min_share: float  # part of the blob's colored pixels that must be this color


# OpenCV HSV: H 0-180, S and V 0-255.
TEAM_COLORS: dict[str, TeamColor] = {
    # Papaya orange. Carpet shadows share the hue but have S about 100 and V under 61.
    "McLaren": TeamColor("papaya", (((5, 150, 120), (20, 255, 255)),), 0.7),
    # The navy is almost black on camera (V under 30), so the red on the car identifies it.
    "Red Bull": TeamColor("red", (((165, 100, 90), (180, 255, 255)), ((0, 100, 90), (3, 255, 255))), 0.4),
}

WORK_WIDTH = 960  # frames are scaled to this width before searching (CC-05)
DILATE_PX = 31  # joins the colored parts of one car into one blob; 31 found all 10 passes on IMG_3374 with no extra (15 and 25 split a McLaren nose off as a red "car")
MIN_BLOB_AREA = 800  # at WORK_WIDTH, after joining
MIN_COLOR_PIXELS = 150  # at WORK_WIDTH
CARS_REFRESH_S = 1.0


class ColorSetupError(ValueError):
    """The cars can't be told apart by color. The message is shown to the user."""


def team_color(team: str) -> Optional[TeamColor]:
    return TEAM_COLORS.get(team.strip())


def check_cars(cars: Iterable[tuple[str, str]]) -> None:
    """CC-08: every car (code, team) needs a built-in color, and no two may share one."""
    by_color: dict[str, str] = {}
    for code, team in cars:
        color = team_color(team)
        if color is None:
            known = ", ".join(TEAM_COLORS)
            raise ColorSetupError(f"{code} ({team}) has no built-in color. Color mode works with: {known}.")
        if color.name in by_color:
            raise ColorSetupError(
                f"{by_color[color.name]} and {code} are both {team}, so color can't tell them apart. "
                "Race one of them, or use AprilTags."
            )
        by_color[color.name] = code


def has_color(frame: np.ndarray) -> bool:
    return frame.ndim == 3 and frame.shape[2] == 3


class ColorDetector:
    """Finds cars by color in a BGR frame (CC-03 to CC-07)."""

    def __init__(self, cars: Callable[[], Sequence[tuple[int, str]]], now: Callable[[], float] = time.monotonic) -> None:
        self._cars_provider = cars
        self._now = now
        self._cars: list[tuple[int, TeamColor]] = []
        self._cars_at = float("-inf")
        self._kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (DILATE_PX, DILATE_PX))

    def _known_cars(self) -> list[tuple[int, TeamColor]]:
        now = self._now()
        if now - self._cars_at >= CARS_REFRESH_S:
            self._cars = [(tag, c) for tag, team in self._cars_provider() if (c := team_color(team)) is not None]
            self._cars_at = now
        return self._cars

    def detect(
        self,
        frame: np.ndarray,
        frame_time: float,
        box: Optional[tuple[int, int, int, int]] = None,
        line: Optional[Line] = None,
    ) -> list[TagDetection]:
        """Cars found in ``box``; with a line, only between its two ends (CC-07: a window or a
        shiny wall beside the track can reflect a car's colors, and that copy must not count)."""
        if not has_color(frame):
            raise ColorSetupError("This camera sends black-and-white images, so color mode can't work. Use AprilTags.")
        cars = self._known_cars()
        if not cars:
            return []
        x0, y0 = 0, 0
        image = frame
        if box is not None:
            x0, y0, x1, y1 = box
            image = frame[y0:y1, x0:x1]
        if image.size == 0:
            return []
        scale = min(1.0, WORK_WIDTH / frame.shape[1])
        small = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1.0 else image
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)

        colors = {c.name: c for _, c in cars}
        masks = {name: self._mask(hsv, c.ranges) for name, c in colors.items()}
        union = np.zeros(hsv.shape[:2], np.uint8)
        for m in masks.values():
            union |= m
        count, labels, stats, centers = cv2.connectedComponentsWithStats(cv2.dilate(union, self._kernel))

        best: dict[str, tuple[int, float, float]] = {}  # color -> (area, x, y), largest blob per color
        for j in range(1, count):
            area = int(stats[j, cv2.CC_STAT_AREA])
            if area < MIN_BLOB_AREA:
                continue
            inside = labels == j
            counts = {name: int(np.count_nonzero(m[inside])) for name, m in masks.items()}
            total = sum(counts.values())
            if total < MIN_COLOR_PIXELS:
                continue
            shares = {name: n / total for name, n in counts.items()}
            qualified = [name for name, share in shares.items() if share >= colors[name].min_share]
            if not qualified:
                continue  # mixed colors: not sure which car (CC-06)
            name = max(qualified, key=shares.get)
            x, y = x0 + centers[j][0] / scale, y0 + centers[j][1] / scale
            if line is not None and not line.within_extent(x, y, 0.0):
                continue
            if name not in best or area > best[name][0]:
                best[name] = (area, x, y)

        found = []
        for tag_id, color in cars:
            if color.name in best:
                _, x, y = best[color.name]
                found.append(TagDetection(tag_id=tag_id, center=(float(x), float(y)), corners=(), frame_time=frame_time))
        return found

    @staticmethod
    def _mask(hsv: np.ndarray, ranges: tuple[HsvRange, ...]) -> np.ndarray:
        out = np.zeros(hsv.shape[:2], np.uint8)
        for lo, hi in ranges:
            out |= cv2.inRange(hsv, np.array(lo, np.uint8), np.array(hi, np.uint8))
        return out
