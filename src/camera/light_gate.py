"""Light gate (LG-01 to LG-14): find a car by what changed, time its nose, then name it.

Like a timing beam at the finish line:

1. A car is everything near the line that differs from the empty track picture,
   dark parts included (the Red Bull's navy, which colour mode can't see).
2. The crossing is timed when the car's nose (its point furthest in the driving
   direction) reaches the line, interpolated between frames. When the nose has
   already left the picture, it is carried on at the car's speed.
3. When the pass is over, the car is named by comparing the colours of the whole
   car, over the whole pass, with the looks taught in Camera setup (a box drawn
   around each whole car). Something that looks like neither car, or stays at
   the line for long (hands, a crash), is ignored.
4. A shape longer than 1.6 cars is two cars nose to tail: the front car is the
   first car length behind the nose, the second car's nose one car length back.

Crossings are reported when the pass is over (a few tenths of a second after
the line); their times are the moment the nose was on the line. The race engine
orders events by time, so a late report changes nothing.

Prototype checked on a 3-minute iPhone recording of 2026-12-01 (24 fps): all 22
real crossings found, none extra, one nose-to-tail pair named the wrong way
round (0.11 s apart). Colour mode on the same recording found 1 of 11 Red Bull
passes.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional, Sequence

import cv2
import numpy as np

from race_engine import CrossingEvent, Origin

from .color_id import ColorSetupError, has_color, matches_frame
from .geometry import Line
from .line_crossing import LineCrossing, TagDetection

WORK_WIDTH = 960
REACH_LENGTHS = 1.1  # watch this many car lengths each side of the line
DIFF_L, DIFF_AB = 30, 22  # Lab difference from the empty track that counts as "car"
CLOSE_PX = 17  # joins the parts of one car (at WORK_WIDTH)
MIN_PIXELS = 0.3  # a car shape has at least this part of the smallest learned car
GONE_S = 0.3  # a pass is over when its shape has been gone this long
MAX_PASS_S = 2.5  # longer at the line: hands or a crash, not a pass
TWO_CARS = 1.6  # a shape this many car lengths long is two cars nose to tail
SIDE_BY_SIDE = 1.6  # a shape this many car widths wide may be cars touching side by side (LG-13) ...
NECK = 0.35  # ... if somewhere in the middle it is this thin compared with the rest,
TWO_WIDE = (1.75, 2.6)  # ... or if it is about two cars wide and its two halves look like two different cars
MAX_DISTANCE = 0.45  # a car must look at least this much like its learned look overall (0 same, 1 nothing in common)
FAR_FACTOR = 1.1  # with two or more: no further from the nearest car than this many times the gap between the cars
MIN_DIFFERENCE = 0.12  # two learned cars must differ at least this much to be told apart
ADAPT = 0.1  # after a clear pass, move the car's look this much towards what was seen (light, blur)
CLEAR_MARGIN = 0.3  # of the gap between the cars
CARS_REFRESH_S = 1.0

N_CLASSES = 12 + 6 + 6 + 3


def color_shares(hsv: np.ndarray) -> np.ndarray:
    """Share of a car's pixels in each colour class: 12 bright hues, 6 deep (dark) hues,
    6 pale hues, then dark, mid and light neutrals. ``hsv`` is an (N, 3) array."""
    out = np.zeros(N_CLASSES)
    if len(hsv) == 0:
        return out
    h = hsv[:, 0].astype(np.int32)
    s = hsv[:, 1].astype(np.int32)
    v = hsv[:, 2].astype(np.int32)
    neutral = s < 60
    bright = ~neutral & (s >= 120) & (v >= 110)
    deep = ~neutral & ~bright & (v < 120)
    pale = ~neutral & ~bright & ~deep
    for mask, first, bins in ((bright, 0, 12), (deep, 12, 6), (pale, 18, 6)):
        if mask.any():
            np.add.at(out, first + (h[mask] * bins) // 180, 1)
    out[24] = np.count_nonzero(neutral & (v < 80))
    out[25] = np.count_nonzero(neutral & (v >= 80) & (v < 170))
    out[26] = np.count_nonzero(neutral & (v >= 170))
    return out / len(hsv)


def look_distance(a: Sequence[float], b: Sequence[float]) -> float:
    """0 for the same colours, 1 for nothing in common."""
    return float(np.abs(np.asarray(a) - np.asarray(b)).sum() / 2)


@dataclass(frozen=True)
class CarLook:
    shares: tuple[float, ...]
    pixels: int  # car pixels at WORK_WIDTH
    length: float  # car length along the driving direction, at WORK_WIDTH
    width: float = 0.0  # car width along the line, at WORK_WIDTH (0: not known, taken as 0.4 x length)

    @property
    def side_width(self) -> float:
        return self.width if self.width > 0 else 0.4 * self.length

    def to_dict(self) -> dict:
        return {
            "shares": [round(v, 5) for v in self.shares],
            "pixels": self.pixels,
            "length": round(self.length, 1),
            "width": round(self.width, 1),
        }

    @staticmethod
    def from_dict(d: dict) -> "CarLook":
        shares = tuple(float(v) for v in d["shares"])
        if len(shares) != N_CLASSES:
            raise ValueError("unknown car look format")
        return CarLook(shares, int(d["pixels"]), float(d["length"]), float(d.get("width", 0.0)))


def _scale(frame: np.ndarray) -> float:
    return min(1.0, WORK_WIDTH / frame.shape[1])


def _small(frame: np.ndarray) -> np.ndarray:
    scale = _scale(frame)
    return cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1.0 else frame


def _lab(image: np.ndarray) -> np.ndarray:
    return cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2LAB), (5, 5), 0).astype(np.int16)


def _changed(small: np.ndarray, empty_lab: np.ndarray) -> np.ndarray:
    d = np.abs(_lab(small) - empty_lab)
    return (d[..., 0] > DIFF_L) | (d[..., 1] + d[..., 2] > DIFF_AB)


def _check_empty(empty: Optional[np.ndarray], frame: np.ndarray) -> np.ndarray:
    if not has_color(frame):
        raise ColorSetupError("This camera sends black-and-white images, so the light gate can't name cars. Use AprilTags.")
    if empty is None:
        raise ColorSetupError("Take the empty track first: remove the cars and press Empty track.")
    if not matches_frame(empty, frame):
        raise ColorSetupError("The camera image size changed: take the empty track again.")
    return empty


def learn_look(
    frame: np.ndarray, region: tuple[int, int, int, int], empty: Optional[np.ndarray], line: Optional[Line]
) -> CarLook:
    """LG-02: the car is what differs from the empty track inside the box drawn around it."""
    empty = _check_empty(empty, frame)
    if line is None:
        raise ColorSetupError("Place and save the start/finish line first.")
    scale = _scale(frame)
    small = _small(frame)
    x0, y0, x1, y1 = (int(round(v * scale)) for v in region)
    changed = _changed(small, _lab(empty))
    inside = np.zeros_like(changed)
    inside[max(0, y0) : max(0, y1), max(0, x0) : max(0, x1)] = True
    car = changed & inside
    car = cv2.morphologyEx(car.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
    pixels = int(car.sum())
    if pixels < 400:
        raise ColorSetupError(
            "Nothing in the box looks different from the empty track. Draw the box around the whole car, "
            "or take the empty track again."
        )
    ys, xs = np.nonzero(car)
    nx, ny = line.normal()
    ahead = (xs / scale) * nx + (ys / scale) * ny  # full-frame pixels along the driving direction
    across = (xs / scale) * -ny + (ys / scale) * nx  # full-frame pixels along the line
    length = float(np.percentile(ahead, 99) - np.percentile(ahead, 1)) * scale
    width = float(np.percentile(across, 99) - np.percentile(across, 1)) * scale
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)[car]
    return CarLook(tuple(color_shares(hsv).tolist()), pixels, max(length, 10.0), max(width, 5.0))


def cars_alike(a: CarLook, b: CarLook) -> bool:
    return look_distance(a.shares, b.shares) < MIN_DIFFERENCE


def check_looks(cars: Iterable[tuple[str, Optional[CarLook]]]) -> None:
    """LG-11: every car in the session needs a learned look, and no two may look alike."""
    cars = list(cars)
    for code, look in cars:
        if look is None:
            raise ColorSetupError(f"Teach {code} for the light gate first (Camera setup, Car colors, Learn {code}, box around the whole car).")
    for i, (a, la) in enumerate(cars):
        for b, lb in cars[i + 1 :]:
            if cars_alike(la, lb):  # type: ignore[arg-type]
                raise ColorSetupError(
                    f"{a} and {b} look alike to the camera, so the light gate can't tell them apart. "
                    "Race one of them, or use AprilTags."
                )


@dataclass
class _Pass:
    start: float
    last: float
    centre: tuple[float, float]
    nose: Optional[float] = None
    speed: Optional[float] = None
    crossed: Optional[float] = None
    nose2: Optional[float] = None
    crossed2: Optional[float] = None
    frames: int = 0
    sums: np.ndarray = field(default_factory=lambda: np.zeros(N_CLASSES))
    weight: float = 0.0
    front_sums: np.ndarray = field(default_factory=lambda: np.zeros(N_CLASSES))
    front_weight: float = 0.0
    back_sums: np.ndarray = field(default_factory=lambda: np.zeros(N_CLASSES))
    back_weight: float = 0.0


class LightGate:
    def __init__(
        self,
        cars: Callable[[], Sequence[tuple[int, CarLook]]],
        empty_track: Callable[[], Optional[np.ndarray]] = lambda: None,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self._cars_provider = cars
        self._empty_provider = empty_track
        self._now = now
        self._cars: dict[int, CarLook] = {}
        self._adapted: dict[int, np.ndarray] = {}
        self._empty: Optional[np.ndarray] = None
        self._empty_lab: Optional[np.ndarray] = None
        self._loaded_at = float("-inf")
        self._geometry_key: Optional[tuple] = None
        self._passes: list[_Pass] = []
        self.seen: list[TagDetection] = []
        self.warning = ""

    # ----- set-up ---------------------------------------------------------

    def refresh(self) -> None:
        """Read the learned looks and the empty track again (after teaching)."""
        self._loaded_at = float("-inf")

    def reset(self) -> None:
        self._passes = []
        self._geometry_key = None

    def _load(self) -> None:
        now = self._now()
        if now - self._loaded_at < CARS_REFRESH_S:
            return
        cars = dict(self._cars_provider())
        if cars.keys() != self._cars.keys() or any(cars[k] != self._cars[k] for k in cars):
            self._adapted = {k: np.asarray(v.shares, float) for k, v in cars.items()}
        self._cars = cars
        empty = self._empty_provider()
        if empty is not self._empty:
            self._empty = empty
            self._empty_lab = None if empty is None else _lab(empty)
        self._loaded_at = now

    def _geometry(self, line: Line, shape: tuple[int, int], scale: float) -> None:
        key = (line.ax, line.ay, line.bx, line.by, line.direction, shape, self._car_length())
        if key == self._geometry_key:
            return
        h, w = shape
        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
        xs, ys = xs / scale, ys / scale  # full-frame pixels
        nx, ny = line.normal()
        self._dist = ((xs - line.ax) * nx + (ys - line.ay) * ny) * scale  # WORK_WIDTH pixels, + past the line
        self._across = ((xs - line.ax) * -ny + (ys - line.ay) * nx) * scale  # WORK_WIDTH pixels along the line
        dx, dy = line.bx - line.ax, line.by - line.ay
        along = ((xs - line.ax) * dx + (ys - line.ay) * dy) / (dx * dx + dy * dy)
        reach = REACH_LENGTHS * self._car_length()
        self._zone = (along >= -0.02) & (along <= 1.02) & (np.abs(self._dist) <= reach)
        self._edge = float(self._dist[self._zone].max()) if self._zone.any() else 0.0
        self._geometry_key = key
        self._passes = []

    def _car_width(self) -> float:
        return float(np.mean([c.side_width for c in self._cars.values()])) if self._cars else 64.0

    def _split_side_by_side(self, inside: np.ndarray, hsv: np.ndarray, depth: int = 0) -> list[np.ndarray]:
        """LG-13: cars touching side by side join into one wide shape; cut it where it is thinnest."""
        car_w = self._car_width()
        a = self._across[inside]
        if depth >= 3 or a.max() - a.min() <= SIDE_BY_SIDE * car_w:
            return [inside]
        lo, hi = a.min() + 0.7 * car_w, a.max() - 0.7 * car_w
        if hi <= lo:
            return [inside]
        edges = np.arange(lo, hi + 4, 4)
        counts, _ = np.histogram(a, bins=edges)
        everywhere, _ = np.histogram(a, bins=np.arange(a.min(), a.max() + 4, 4))
        typical = float(np.median(everywhere[everywhere > 0]))
        cut = edges[int(np.argmin(counts))] + 2
        left = inside & (self._across < cut)
        right = inside & (self._across >= cut)
        smallest = MIN_PIXELS * min(c.pixels for c in self._cars.values()) if self._cars else 0
        if left.sum() < smallest or right.sum() < smallest:
            return [inside]
        if counts.min() > NECK * typical:
            # No clear gap (wheels pressed together). Split only if it is two cars wide and the two
            # halves look like two different cars; a single car seen wide stays whole.
            wide = (a.max() - a.min()) / car_w
            if not (TWO_WIDE[0] <= wide <= TWO_WIDE[1]):
                return [inside]
            nl, fl, _ = self._nearest(color_shares(hsv[left]))
            nr, fr, _ = self._nearest(color_shares(hsv[right]))
            if nl is None or nr is None or nl == nr or fl > 1.0 or fr > 1.0:
                return [inside]
        return self._split_side_by_side(left, hsv, depth + 1) + self._split_side_by_side(right, hsv, depth + 1)

    def _car_length(self) -> float:
        return float(np.mean([c.length for c in self._cars.values()])) if self._cars else 160.0

    # ----- naming ---------------------------------------------------------

    def _weights(self) -> Optional[np.ndarray]:
        """LG-10: weigh each colour class by how much the learned cars differ in it, so colours
        every car shows (black, carpet smeared in by blur) don't drown the ones that tell them apart."""
        if len(self._cars) < 2:
            return None
        spread = np.var(np.array([v.shares for v in self._cars.values()]), axis=0)
        return spread / spread.sum() if spread.sum() > 0 else None

    def _distance(self, a: np.ndarray, b: np.ndarray, w: Optional[np.ndarray]) -> float:
        return look_distance(a, b) if w is None else float(np.sqrt((w * (a - b) ** 2).sum()))

    def _gap(self, w: Optional[np.ndarray]) -> float:
        looks = [np.asarray(v.shares) for v in self._cars.values()]
        gaps = [self._distance(a, b, w) for i, a in enumerate(looks) for b in looks[i + 1 :]]
        return min(gaps) if gaps else 1.0

    def _nearest(self, shares: np.ndarray) -> tuple[Optional[int], float, float]:
        """(tag, distance as a share of the allowed distance, margin to the next car as a share of the gap)."""
        w = self._weights()
        scores = sorted((self._distance(shares, v, w), tag) for tag, v in self._adapted.items())
        if not scores:
            return None, 9.0, 0.0
        best, tag = scores[0]
        overall = look_distance(shares, self._adapted[tag]) / MAX_DISTANCE  # colours no learned car has count here
        if w is None:
            return tag, overall, 1.0
        gap = self._gap(w)
        return tag, max(best / (FAR_FACTOR * gap), overall), (scores[1][0] - best) / gap

    # ----- frames -----------------------------------------------------------

    def update(self, frame: np.ndarray, frame_time: float, line: Optional[Line]) -> list[LineCrossing]:
        self._load()
        self.seen = []
        if line is None or not self._cars:
            return []
        try:
            empty = _check_empty(self._empty, frame)
        except ColorSetupError as e:
            self.warning = str(e)
            return []
        self.warning = ""
        scale = _scale(frame)
        small = _small(frame)
        if self._empty_lab is None or self._empty_lab.shape[:2] != small.shape[:2]:
            self._empty_lab = _lab(cv2.resize(empty, (small.shape[1], small.shape[0])))
        self._geometry(line, small.shape[:2], scale)
        car_len = self._car_length()
        changed = _changed(small, self._empty_lab) & self._zone
        joined = cv2.morphologyEx(changed.astype(np.uint8) * 255, cv2.MORPH_CLOSE, np.ones((CLOSE_PX, CLOSE_PX), np.uint8))
        count, labels, stats, centres = cv2.connectedComponentsWithStats(joined)
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        min_pixels = MIN_PIXELS * min(c.pixels for c in self._cars.values())
        shapes = []
        for j in range(1, count):
            if stats[j, cv2.CC_STAT_AREA] < min_pixels:
                continue
            for inside in self._split_side_by_side((labels == j) & changed, hsv):
                n = int(inside.sum())
                if n < min_pixels:
                    continue
                ys, xs = np.nonzero(inside)
                shapes.append((inside, n, self._dist[inside], (float(xs.mean()), float(ys.mean()))))

        out: list[LineCrossing] = []
        used: set[int] = set()
        for inside, n, d, centre in shapes:
            p = self._match(centre, frame_time, car_len, used)
            used.add(id(p))
            self._follow(p, inside, n, d, hsv, frame_time, car_len, centre)
            tag, far, _ = self._nearest(color_shares(hsv[inside]))
            if tag is not None and far <= 1.0:
                cx, cy = centre
                self.seen.append(TagDetection(tag_id=tag, center=(cx / scale, cy / scale), corners=(), frame_time=frame_time))
        for p in [p for p in self._passes if frame_time - p.last > GONE_S]:
            self._passes.remove(p)
            out += self._finish(p)
        return out

    def flush(self) -> list[LineCrossing]:
        out = []
        for p in self._passes:
            out += self._finish(p)
        self._passes = []
        return out

    def _match(self, centre, t: float, car_len: float, used: set[int]) -> _Pass:
        best, best_d = None, 0.8 * car_len
        for p in self._passes:
            if id(p) in used or t - p.last > GONE_S:
                continue
            d = float(np.hypot(centre[0] - p.centre[0], centre[1] - p.centre[1]))
            if d < best_d:
                best, best_d = p, d
        if best is None:
            best = _Pass(start=t, last=t, centre=centre)
            self._passes.append(best)
        return best

    def _follow(self, p: _Pass, inside, n: int, d: np.ndarray, hsv, t: float, car_len: float, centre) -> None:
        nose = float(d.max())
        extent = float(d.max() - d.min())
        cut_off = nose >= self._edge - 4
        if cut_off and p.nose is not None and p.speed and t > p.last:
            nose = p.nose + p.speed * (t - p.last)  # the nose has left the picture (LG-05)
        elif p.nose is not None and t > p.last:
            p.speed = (nose - p.nose) / (t - p.last)
        if p.nose is not None and t > p.last and p.nose < 0 <= nose and p.crossed is None:
            p.crossed = p.last + (t - p.last) * (-p.nose) / (nose - p.nose)  # LG-04
        shares = color_shares(hsv[inside])
        p.sums += shares * n
        p.weight += n
        if extent > TWO_CARS * car_len:  # two cars nose to tail (LG-07)
            nose2 = nose - car_len
            if p.nose2 is not None and t > p.last and p.nose2 < 0 <= nose2 and p.crossed2 is None:
                p.crossed2 = p.last + (t - p.last) * (-p.nose2) / (nose2 - p.nose2)
            p.nose2 = nose2
            dd = self._dist[inside]
            back = dd < nose2
            hs = hsv[inside]
            if back.sum() > 100:
                p.back_sums += color_shares(hs[back]) * int(back.sum())
                p.back_weight += int(back.sum())
            if not cut_off and (~back).sum() > 100:
                p.front_sums += color_shares(hs[~back]) * int((~back).sum())
                p.front_weight += int((~back).sum())
        elif not cut_off:
            p.front_sums += shares * n
            p.front_weight += n
        p.nose, p.last, p.centre = nose, t, centre
        p.frames += 1

    def _event(self, tag: int, t: float, frames: int) -> LineCrossing:
        return LineCrossing(CrossingEvent(tag_id=tag, time=t, origin=Origin.CAMERA), frames_seen=frames)

    def _finish(self, p: _Pass) -> list[LineCrossing]:
        if p.crossed is None or p.weight == 0:
            return []
        if p.last - p.start > MAX_PASS_S:
            return []  # hands or a crash at the line (LG-08)
        whole = p.sums / p.weight
        if p.crossed2 is not None and p.front_weight and p.back_weight:
            front, _, _ = self._nearest(p.front_sums / p.front_weight)
            back, _, _ = self._nearest(p.back_sums / p.back_weight)
            if front is not None and back is not None and front != back:
                return [self._event(front, p.crossed, p.frames), self._event(back, p.crossed2, p.frames)]
        tag, far, margin = self._nearest(whole)
        if tag is None or far > 1.0:
            return []  # looks like neither car (LG-08)
        if margin >= CLEAR_MARGIN:  # LG-09: follow slow changes in light and blur
            self._adapted[tag] = (1 - ADAPT) * self._adapted[tag] + ADAPT * whole
        return [self._event(tag, p.crossed, p.frames)]
