"""Camera settings (domain entity CameraSettings) with validation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

Point = tuple[float, float]

MIN_LINE_FRACTION = 0.05
ID_MODES = ("tag", "color", "gate")  # how cars are identified (CC-01, LG-01)


class CameraSettingsError(ValueError):
    """Camera settings that break a rule. The message is shown to the user."""


@dataclass(frozen=True)
class CameraSettings:
    device_index: int = 0
    line_start: Optional[Point] = None  # fractions of width and height
    line_end: Optional[Point] = None
    direction: int = 1
    roi_margin_px: int = 150
    tag_size_mm: float = 15.0
    id_mode: str = "tag"

    @property
    def has_line(self) -> bool:
        return self.line_start is not None and self.line_end is not None

    def validate(self) -> "CameraSettings":
        if not (0 <= self.device_index <= 9):
            raise CameraSettingsError("Camera device must be between 0 and 9.")
        if self.direction not in (1, -1):
            raise CameraSettingsError("Direction must be 1 or -1.")
        if not (40 <= self.roi_margin_px <= 400):
            raise CameraSettingsError("Search margin must be between 40 and 400 pixels.")
        if not (10 <= self.tag_size_mm <= 25):
            raise CameraSettingsError("Tag size must be between 10 and 25 mm.")
        if self.id_mode not in ID_MODES:
            raise CameraSettingsError("Identify cars by AprilTag, color or light gate.")
        if (self.line_start is None) != (self.line_end is None):
            raise CameraSettingsError("Set both ends of the line.")
        if self.has_line:
            for x, y in (self.line_start, self.line_end):  # type: ignore[misc]
                if not (0 <= x <= 1 and 0 <= y <= 1):
                    raise CameraSettingsError("Line ends must be inside the camera image.")
            (ax, ay), (bx, by) = self.line_start, self.line_end  # type: ignore[misc]
            if ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5 < MIN_LINE_FRACTION:
                raise CameraSettingsError("The line is too short. Click two points further apart.")
        return self

    def to_dict(self) -> dict[str, Any]:
        return {
            "device_index": self.device_index,
            "line_start": list(self.line_start) if self.line_start else None,
            "line_end": list(self.line_end) if self.line_end else None,
            "direction": self.direction,
            "roi_margin_px": self.roi_margin_px,
            "tag_size_mm": self.tag_size_mm,
            "id_mode": self.id_mode,
        }

    @staticmethod
    def from_dict(d: Optional[dict[str, Any]]) -> "CameraSettings":
        if not d:
            return CameraSettings()

        def point(v: Any) -> Optional[Point]:
            return None if v is None else (float(v[0]), float(v[1]))

        return CameraSettings(
            device_index=int(d.get("device_index", 0)),
            line_start=point(d.get("line_start")),
            line_end=point(d.get("line_end")),
            direction=int(d.get("direction", 1)),
            roi_margin_px=int(d.get("roi_margin_px", 150)),
            tag_size_mm=float(d.get("tag_size_mm", 15.0)),
            id_mode=str(d.get("id_mode", "tag")),
        )
