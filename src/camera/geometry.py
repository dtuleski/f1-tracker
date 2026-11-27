"""Start/finish line geometry (CR-13, CR-20, CR-21)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from .settings import CameraSettings

EXTENT = 0.10  # segment extended by 10% of its length at each end


@dataclass(frozen=True)
class Line:
    ax: float
    ay: float
    bx: float
    by: float
    direction: int = 1

    @property
    def length(self) -> float:
        return math.hypot(self.bx - self.ax, self.by - self.ay)

    def signed_distance(self, x: float, y: float) -> float:
        """Pixels from the line; positive means past it in race direction."""
        cross = (self.bx - self.ax) * (y - self.ay) - (self.by - self.ay) * (x - self.ax)
        return self.direction * cross / self.length

    def projection(self, x: float, y: float) -> float:
        """Position along A-B: 0 at A, 1 at B."""
        dx, dy = self.bx - self.ax, self.by - self.ay
        return ((x - self.ax) * dx + (y - self.ay) * dy) / (dx * dx + dy * dy)

    def within_extent(self, x: float, y: float, extent: float = EXTENT) -> bool:
        return -extent <= self.projection(x, y) <= 1 + extent

    def normal(self) -> tuple[float, float]:
        """Unit vector pointing to the positive side."""
        dx, dy = (self.bx - self.ax) / self.length, (self.by - self.ay) / self.length
        return (-dy * self.direction, dx * self.direction)


def line_from_settings(settings: CameraSettings, width: int, height: int) -> Optional[Line]:
    if not settings.has_line:
        return None
    (ax, ay), (bx, by) = settings.line_start, settings.line_end  # type: ignore[misc]
    return Line(ax * width, ay * height, bx * width, by * height, settings.direction)


def search_box(line: Optional[Line], margin: int, width: int, height: int) -> tuple[int, int, int, int]:
    """(x0, y0, x1, y1) around the line plus ``margin``, clipped to the frame; whole frame without a line."""
    if line is None:
        return (0, 0, width, height)
    x0 = max(0, int(math.floor(min(line.ax, line.bx) - margin)))
    y0 = max(0, int(math.floor(min(line.ay, line.by) - margin)))
    x1 = min(width, int(math.ceil(max(line.ax, line.bx) + margin)))
    y1 = min(height, int(math.ceil(max(line.ay, line.by) + margin)))
    return (x0, y0, x1, y1)
