"""Synthetic top views of the two cars for color tests (BGR, carpet grey background)."""
from __future__ import annotations

import numpy as np

W, H = 1280, 720
CARPET = (175, 178, 180)
PAPAYA = (0, 128, 255)  # HSV about (15, 255, 255)
RED = (30, 30, 220)  # HSV about (0, 220, 220)
NAVY = (60, 30, 20)  # too dark to count, like the real Red Bull blue
YELLOW = (0, 215, 255)  # HSV about (25, 255, 255): neither papaya nor red
BLACK = (20, 20, 20)
WARM_LIT = (120, 170, 215)  # carpet under a warm lamp: HSV about (14, 112, 215), "colored" like papaya


def lamp(frame: np.ndarray, center: tuple[int, int], radius: int = 160) -> np.ndarray:
    """A warm lamp's spot on the carpet."""
    import cv2

    spot = frame.copy()
    cv2.circle(spot, center, radius, WARM_LIT, -1)
    keep = np.all(frame == CARPET, axis=2)  # light only the bare carpet; cars keep their colors
    frame[keep] = spot[keep]
    return frame


def around(center: tuple[float, float], half_w: int = 50, half_h: int = 100) -> tuple[int, int, int, int]:
    """A box drawn around a car at ``center`` (pixels)."""
    x, y = int(center[0]), int(center[1])
    return (x - half_w, y - half_h, x + half_w, y + half_h)


def paint(frame: np.ndarray, y0: int, y1: int, x0: int, x1: int, color) -> None:
    """Fill a rectangle, clipped to the frame (cars can be half out of view)."""
    h, w = frame.shape[:2]
    y0, y1, x0, x1 = max(0, y0), min(h, y1), max(0, x0), min(w, x1)
    if y0 < y1 and x0 < x1:
        frame[y0:y1, x0:x1] = color


def carpet() -> np.ndarray:
    return np.full((H, W, 3), CARPET, np.uint8)


def mclaren(frame: np.ndarray, center: tuple[float, float]) -> np.ndarray:
    """Papaya body and wings with black gaps, about 70 x 180 px, nose towards smaller y."""
    x, y = int(center[0]), int(center[1])
    paint(frame, y - 90, y - 75, x - 35, x + 35, PAPAYA)  # front wing
    paint(frame, y - 70, y - 40, x - 8, x + 8, PAPAYA)  # nose
    paint(frame, y - 40, y + 60, x - 25, x + 25, BLACK)  # body
    paint(frame, y - 30, y + 50, x - 20, x - 8, PAPAYA)  # sidepods
    paint(frame, y - 30, y + 50, x + 8, x + 20, PAPAYA)
    paint(frame, y + 70, y + 90, x - 35, x + 35, PAPAYA)  # rear wing
    return frame


def red_bull(frame: np.ndarray, center: tuple[float, float]) -> np.ndarray:
    """Navy body with red wings and stripes and a yellow nose, about 70 x 180 px."""
    x, y = int(center[0]), int(center[1])
    paint(frame, y - 90, y + 90, x - 25, x + 25, NAVY)
    paint(frame, y - 90, y - 75, x - 35, x + 35, RED)  # front wing
    paint(frame, y - 70, y - 40, x - 8, x + 8, YELLOW)  # nose
    paint(frame, y - 30, y + 50, x - 22, x - 12, RED)  # stripes
    paint(frame, y - 30, y + 50, x + 12, x + 22, RED)
    paint(frame, y - 30, y + 10, x - 6, x + 6, PAPAYA)  # some orange in the livery
    paint(frame, y + 70, y + 90, x - 35, x + 35, RED)  # rear wing
    return frame
