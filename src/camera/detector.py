"""Tag Detector (CR-12, CR-13): finds tag25h9 tags in a frame."""

from __future__ import annotations

from typing import Optional

import cv2
import numpy as np

from .constants import MAX_TAG_ID
from .line_crossing import TagDetection
from .tags import dictionary


def to_gray(frame: np.ndarray) -> np.ndarray:
    if frame.ndim == 3:
        return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return frame


class TagDetector:
    def __init__(self) -> None:
        params = cv2.aruco.DetectorParameters()
        params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        self._detector = cv2.aruco.ArucoDetector(dictionary(), params)

    def detect(
        self, gray: np.ndarray, frame_time: float, box: Optional[tuple[int, int, int, int]] = None
    ) -> list[TagDetection]:
        x0, y0 = 0, 0
        image = gray
        if box is not None:
            x0, y0, x1, y1 = box
            image = gray[y0:y1, x0:x1]
        if image.size == 0:
            return []
        corners, ids, _ = self._detector.detectMarkers(image)
        if ids is None:
            return []
        out = []
        for quad, tag_id in zip(corners, ids.ravel()):
            if not (0 <= int(tag_id) <= MAX_TAG_ID):
                continue
            pts = quad.reshape(4, 2) + np.array([x0, y0], dtype=np.float32)
            cx, cy = pts.mean(axis=0)
            out.append(
                TagDetection(
                    tag_id=int(tag_id),
                    center=(float(cx), float(cy)),
                    corners=tuple((float(x), float(y)) for x, y in pts),
                    frame_time=frame_time,
                )
            )
        return out
