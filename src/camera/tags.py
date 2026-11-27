"""AprilTag tag25h9 patterns (CR-01)."""

from __future__ import annotations

from functools import lru_cache

import cv2
import numpy as np

from .constants import MAX_TAG_ID, TAG_GRID


@lru_cache(maxsize=1)
def dictionary() -> "cv2.aruco.Dictionary":
    return cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_25h9)


def check_tag_id(tag_id: int) -> None:
    if not (0 <= tag_id <= MAX_TAG_ID):
        raise ValueError(f"Tag ID must be between 0 and {MAX_TAG_ID}.")


def tag_bits(tag_id: int) -> np.ndarray:
    """7x7 boolean grid, True for white cells (outer ring is the black border)."""
    check_tag_id(tag_id)
    image = cv2.aruco.generateImageMarker(dictionary(), tag_id, TAG_GRID)
    return image > 127


def render_tag(tag_id: int, size_px: int, quiet_cells: int = 1) -> np.ndarray:
    """Grayscale image of the tag ``size_px`` wide, with a white border of ``quiet_cells`` cells."""
    bits = tag_bits(tag_id).astype(np.uint8) * 255
    tag = cv2.resize(bits, (size_px, size_px), interpolation=cv2.INTER_NEAREST)
    pad = max(1, round(size_px / TAG_GRID * quiet_cells))
    return cv2.copyMakeBorder(tag, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)
