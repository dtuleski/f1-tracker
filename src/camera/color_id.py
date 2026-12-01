"""Color identification (CC-01 to CC-16): find cars by colors learned from the camera.

Fixed color ranges failed in the live iPhone feed: its color balance changes
with the light, and there the blurred Red Bull livery fell inside the
McLaren's orange. So each car's colors are learned in Camera setup, as this
camera sees them now: a hue profile of the car's colored pixels, its size
and its length.

In each frame, colored parts close together (less than 0.4 of a car length)
are one car; it is named after the learned profile it matches best. Each car
found is reported as a TagDetection with that car's tag ID, so the line
crossing and session code work unchanged.

With an empty track taken (CC-17), only colored pixels that differ from it
count, so lit or tinted carpet is never part of a car. A car is learned from
the box the user draws around it (CC-18).

Tuned on two recordings of 2026-11-29: the slow-motion clip IMG_3374 (10 of
10 passes, none extra) and a live iPhone recording with one car at a time
(6 Red Bull and 5 McLaren passes, none extra).
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from itertools import combinations
from typing import Callable, Iterable, Optional, Sequence

import cv2
import numpy as np

from .geometry import Line
from .line_crossing import LineCrossing, TagDetection

WORK_WIDTH = 960  # frames are scaled to this width first, so sizes don't depend on the resolution (CC-05)
S_MIN, V_MIN = 90, 70  # colored: carpet, shadows and the dark navy fall below this
HUE_BINS = 30  # 6 hue steps (12 degrees) per bin
PART_JOIN_PX = 15  # joins specks into parts
MIN_PART_PIXELS = 30
GROUP_FACTOR = 0.4  # parts closer than this many car lengths are one car (0.5 merged nose-to-tail cars)
MIN_SIMILARITY = 0.5  # a car must match its profile at least this well (histogram intersection 0-1)
MIN_SIZE = 0.2  # and have at least this part of the learned colored pixels (blur and edges lose some)
MAX_PROFILE_SIMILARITY = 0.7  # two cars more alike than this can't be told apart (CC-08)
# A pixel differs from the empty track (CC-17) when its hue, saturation or brightness moved this much.
# Lit carpet keeps its hue and saturation; a car over it changes at least one of them.
DIFF_HUE, DIFF_SAT, DIFF_VAL = 8, 45, 60
MIN_LEARN_PIXELS = 300
SAME_PASS_S = 0.3  # CC-19: two names crossing this close in time ...
SAME_PASS_ALONG = 0.08  # ... and this close along the line (share of its length) are one car
CARS_REFRESH_S = 1.0


class ColorSetupError(ValueError):
    """Color mode can't be used like this. The message is shown to the user."""


@dataclass(frozen=True)
class ColorProfile:
    hist: tuple[float, ...]  # share of colored pixels per hue bin, sums to 1
    pixels: int  # colored pixels of the car at WORK_WIDTH
    length: float  # car length in pixels at WORK_WIDTH

    def to_dict(self) -> dict:
        return {"hist": [round(v, 5) for v in self.hist], "pixels": self.pixels, "length": round(self.length, 1)}

    @staticmethod
    def from_dict(d: dict) -> "ColorProfile":
        hist = tuple(float(v) for v in d["hist"])
        if len(hist) != HUE_BINS:
            raise ValueError("unknown color profile format")
        return ColorProfile(hist, int(d["pixels"]), float(d["length"]))


def has_color(frame: np.ndarray) -> bool:
    return frame.ndim == 3 and frame.shape[2] == 3


def similarity(a: Sequence[float], b: Sequence[float]) -> float:
    """Histogram intersection: 1 for the same colors, 0 for no colors in common."""
    return float(np.minimum(np.asarray(a), np.asarray(b)).sum())


def _hist(hues: np.ndarray) -> np.ndarray:
    counts = np.bincount((hues.astype(np.int32) * HUE_BINS) // 180, minlength=HUE_BINS)[:HUE_BINS].astype(float)
    return counts / max(1.0, counts.sum())


def _scale(frame: np.ndarray) -> float:
    return min(1.0, WORK_WIDTH / frame.shape[1])


def empty_track_image(frame: np.ndarray) -> np.ndarray:
    """CC-17: the whole frame at WORK_WIDTH, kept as the look of the empty track."""
    if not has_color(frame):
        raise ColorSetupError("This camera sends black-and-white images, so color mode can't work. Use AprilTags.")
    scale = _scale(frame)
    return cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1.0 else frame.copy()


def matches_frame(empty: Optional[np.ndarray], frame: np.ndarray) -> bool:
    """The empty track was taken with the same image size as this frame."""
    if empty is None:
        return False
    scale = _scale(frame)
    return abs(empty.shape[1] - frame.shape[1] * scale) <= 2 and abs(empty.shape[0] - frame.shape[0] * scale) <= 2


def _changed(hsv: np.ndarray, empty_hsv: np.ndarray) -> np.ndarray:
    dh = np.abs(hsv[..., 0].astype(np.int16) - empty_hsv[..., 0].astype(np.int16))
    dh = np.minimum(dh, 180 - dh)
    ds = np.abs(hsv[..., 1].astype(np.int16) - empty_hsv[..., 1].astype(np.int16))
    dv = np.abs(hsv[..., 2].astype(np.int16) - empty_hsv[..., 2].astype(np.int16))
    return (dh > DIFF_HUE) | (ds > DIFF_SAT) | (dv > DIFF_VAL)


def _prepare(frame: np.ndarray, box: Optional[tuple[int, int, int, int]], empty: Optional[np.ndarray] = None):
    if not has_color(frame):
        raise ColorSetupError("This camera sends black-and-white images, so color mode can't work. Use AprilTags.")
    x0, y0, x1, y1 = box if box is not None else (0, 0, frame.shape[1], frame.shape[0])
    image = frame[y0:y1, x0:x1]
    scale = _scale(frame)
    if image.size == 0:
        return None
    small = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1.0 else image
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    colored = (hsv[..., 1] >= S_MIN) & (hsv[..., 2] >= V_MIN)
    if empty is not None and matches_frame(empty, frame):
        part = empty[int(round(y0 * scale)) : int(round(y1 * scale)), int(round(x0 * scale)) : int(round(x1 * scale))]
        if part.size:
            part = cv2.resize(part, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_NEAREST)
            colored &= _changed(hsv, cv2.cvtColor(part, cv2.COLOR_BGR2HSV))
    mask = colored.astype(np.uint8) * 255
    return hsv, mask, scale, x0, y0


def _kernel(px: int) -> np.ndarray:
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (px, px))


def learn_profile(
    frame: np.ndarray, region: Optional[tuple[int, int, int, int]] = None, empty: Optional[np.ndarray] = None
) -> ColorProfile:
    """CC-13, CC-18: the car is the colored pixels inside ``region`` (the box drawn around it) that
    differ from the empty track."""
    prepared = _prepare(frame, region, empty)
    if prepared is None:
        raise ColorSetupError("Draw a bigger box around the car.")
    hsv, mask, _, _, _ = prepared
    inside = mask > 0
    pixels = int(inside.sum())
    if pixels < MIN_LEARN_PIXELS:
        if empty is not None and matches_frame(empty, frame):
            raise ColorSetupError(
                "Nothing colored in the box looks different from the empty track. "
                "Check the car is inside the box, or take the empty track again."
            )
        raise ColorSetupError("The car looks too small or too dull. Draw the box around it, add light, and try again.")
    ys, xs = np.nonzero(inside)
    length = float(max(np.percentile(xs, 98) - np.percentile(xs, 2), np.percentile(ys, 98) - np.percentile(ys, 2)))
    return ColorProfile(tuple(_hist(hsv[..., 0][inside]).tolist()), pixels, max(length, 1.0))


def check_cars(cars: Iterable[tuple[str, Optional[ColorProfile]]]) -> None:
    """CC-08: every car needs learned colors, and no two may look alike."""
    cars = list(cars)
    for code, profile in cars:
        if profile is None:
            raise ColorSetupError(f"Teach {code}'s colors in Camera setup first (Car colors, Learn {code}).")
    for (a, pa), (b, pb) in combinations(cars, 2):
        if similarity(pa.hist, pb.hist) > MAX_PROFILE_SIMILARITY:  # type: ignore[union-attr]
            raise ColorSetupError(
                f"{a} and {b} look alike to the camera, so color can't tell them apart. "
                "Race one of them, or use AprilTags."
            )


class SamePassFilter:
    """CC-19: one pass, one car. When a blurred car is named as two cars that cross at the same
    time and place, keep the name read in more frames of the pass. Crossings are held for
    SAME_PASS_S so a better reading can still replace them; their times are not changed."""

    def __init__(self, window: float = SAME_PASS_S, along: float = SAME_PASS_ALONG) -> None:
        self.window = window
        self.along = along
        self._pending: list[LineCrossing] = []

    def _same_pass(self, a: LineCrossing, b: LineCrossing) -> bool:
        if a.event.tag_id == b.event.tag_id or abs(a.event.time - b.event.time) > self.window:
            return False
        return a.along is None or b.along is None or abs(a.along - b.along) <= self.along

    def update(self, crossings: Iterable[LineCrossing], now: float) -> list[LineCrossing]:
        for c in crossings:
            rival = next((p for p in self._pending if self._same_pass(p, c)), None)
            if rival is None:
                self._pending.append(c)
            elif c.frames_seen > rival.frames_seen:
                self._pending[self._pending.index(rival)] = c
        ready = [p for p in self._pending if now - p.event.time > self.window]
        self._pending = [p for p in self._pending if now - p.event.time <= self.window]
        return ready

    def flush(self) -> list[LineCrossing]:
        ready, self._pending = self._pending, []
        return ready

    def clear(self) -> None:
        self._pending = []


class ColorDetector:
    """Finds the learned cars in a BGR frame (CC-03, CC-06, CC-07, CC-14, CC-15)."""

    def __init__(
        self,
        cars: Callable[[], Sequence[tuple[int, ColorProfile]]],
        now: Callable[[], float] = time.monotonic,
        empty_track: Callable[[], Optional[np.ndarray]] = lambda: None,
    ) -> None:
        self._cars_provider = cars
        self._empty_provider = empty_track
        self._now = now
        self._cars: list[tuple[int, ColorProfile]] = []
        self._empty: Optional[np.ndarray] = None
        self._cars_at = float("-inf")
        self.warning = ""

    def refresh(self) -> None:
        """Read the learned colors again on the next frame (after teaching a car)."""
        self._cars_at = float("-inf")

    def _known_cars(self) -> list[tuple[int, ColorProfile]]:
        now = self._now()
        if now - self._cars_at >= CARS_REFRESH_S:
            self._cars = list(self._cars_provider())
            self._empty = self._empty_provider()
            self._cars_at = now
        return self._cars

    def detect(
        self,
        frame: np.ndarray,
        frame_time: float,
        box: Optional[tuple[int, int, int, int]] = None,
        line: Optional[Line] = None,
    ) -> list[TagDetection]:
        """Cars found in ``box``; with a line, only between its two ends (a window or a shiny
        rail beside the track can reflect a car's colors, and that copy must not count)."""
        cars = self._known_cars()
        empty = self._empty
        if empty is not None and not matches_frame(empty, frame):
            self.warning = "The camera image size changed: take the empty track again."
            empty = None
        else:
            self.warning = ""
        prepared = _prepare(frame, box, empty)
        if prepared is None or not cars:
            return []
        hsv, mask, scale, x0, y0 = prepared
        count, labels, _, _ = cv2.connectedComponentsWithStats(cv2.dilate(mask, _kernel(PART_JOIN_PX)))
        parts = []  # (pixel mask, colored pixel count, centre)
        for j in range(1, count):
            inside = (labels == j) & (mask > 0)
            n = int(inside.sum())
            if n < MIN_PART_PIXELS:
                continue
            ys, xs = np.nonzero(inside)
            parts.append((inside, n, (float(xs.mean()), float(ys.mean()))))

        # Parts closer than GROUP_FACTOR car lengths belong to one car (CC-14).
        reach = GROUP_FACTOR * min(p.length for _, p in cars)
        group = list(range(len(parts)))

        def root(i: int) -> int:
            while group[i] != i:
                group[i] = group[group[i]]
                i = group[i]
            return i

        for a, b in combinations(range(len(parts)), 2):
            (ax, ay), (bx, by) = parts[a][2], parts[b][2]
            if (ax - bx) ** 2 + (ay - by) ** 2 <= reach**2:
                group[root(a)] = root(b)
        members: dict[int, list[int]] = {}
        for i in range(len(parts)):
            members.setdefault(root(i), []).append(i)

        best: dict[int, tuple[int, float, float]] = {}  # tag -> (pixels, x, y), the largest match per car
        for idx in members.values():
            inside = np.zeros(mask.shape, bool)
            for i in idx:
                inside |= parts[i][0]
            n = int(inside.sum())
            ys, xs = np.nonzero(inside)
            x, y = x0 + float(xs.mean()) / scale, y0 + float(ys.mean()) / scale
            if line is not None and not line.within_extent(x, y, 0.0):
                continue
            hist = _hist(hsv[..., 0][inside])
            scores = [(similarity(hist, p.hist), tag, p) for tag, p in cars]
            score, tag, profile = max(scores, key=lambda s: s[0])
            if score < MIN_SIMILARITY or n < MIN_SIZE * profile.pixels:
                continue  # not like any learned car, or a small spot (CC-15)
            if tag not in best or n > best[tag][0]:
                best[tag] = (n, x, y)
        return [
            TagDetection(tag_id=tag, center=(x, y), corners=(), frame_time=frame_time)
            for tag, (_, x, y) in sorted(best.items())
        ]
