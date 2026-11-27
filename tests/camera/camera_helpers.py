"""Synthetic frames for camera tests."""

from __future__ import annotations

import numpy as np

from camera.tags import render_tag

WIDTH, HEIGHT = 1280, 800


def blank(value: int = 200) -> np.ndarray:
    return np.full((HEIGHT, WIDTH), value, np.uint8)


def place(frame: np.ndarray, tag_id: int, center: tuple[float, float], size_px: int = 35) -> np.ndarray:
    """Paste a tag (with its white border) centred on ``center``."""
    tag = render_tag(tag_id, size_px)
    h, w = tag.shape
    x0, y0 = int(round(center[0] - w / 2)), int(round(center[1] - h / 2))
    frame[y0 : y0 + h, x0 : x0 + w] = tag
    return frame


def pass_frames(tags: dict[int, float], y_start: float, speed_px_s: float, fps: float, count: int, t0: float = 10.0):
    """Frames of tags at x positions ``tags`` (tag -> x) moving down the image."""
    for k in range(count):
        t = t0 + k / fps
        y = y_start + speed_px_s * (t - t0)
        frame = blank()
        for tag_id, x in tags.items():
            place(frame, tag_id, (x, y))
        yield t, frame
