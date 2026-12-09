"""Camera Capture (CR-10, CR-11): frame sources."""

from __future__ import annotations

import sys
from typing import Callable, Iterator, Optional, Protocol

import cv2
import numpy as np

from .constants import DEFAULT_FPS, DEFAULT_HEIGHT, DEFAULT_WIDTH

# Each system's own camera layer, tried in order. On Windows, DirectShow opens the
# usual webcams; Media Foundation is the fallback (it hung on a laptop's built-in
# webcam, so it is not first).
BACKENDS = {
    "darwin": ("CAP_AVFOUNDATION",),
    "win32": ("CAP_DSHOW", "CAP_MSMF"),
    "linux": ("CAP_V4L2",),
}


def camera_backends(platform: str = sys.platform) -> list[int]:
    """OpenCV capture backends for this system, best first; any other system lets OpenCV choose."""
    names = BACKENDS.get("linux" if platform.startswith("linux") else platform, ())
    return [getattr(cv2, n) for n in names if hasattr(cv2, n)] or [cv2.CAP_ANY]


def fourcc_text(value: float) -> str:
    """The video format as four letters (MJPG, YUY2), or "" when the camera layer reports something else.

    DirectShow reports part of its own format ID instead, which is not four letters.
    """
    code = int(value) & 0xFFFFFFFF
    text = "".join(chr((code >> 8 * i) & 0xFF) for i in range(4)).strip("\x00 ")
    return text if text.isascii() and text.replace(" ", "").isalnum() else ""


class CameraError(Exception):
    """The camera can't be opened or read. The message is shown to the user."""


class FrameSource(Protocol):
    def open(self) -> dict:
        """Open and return what the camera actually delivers: width, height, fps, fourcc."""

    def read(self) -> tuple[bool, Optional[np.ndarray]]: ...

    def close(self) -> None: ...


class OpenCVCamera:
    """Camera through the system's own camera layer (see BACKENDS), asking for MJPG 1280x800 at 100 fps."""

    def __init__(
        self,
        device_index: int,
        width: int = DEFAULT_WIDTH,
        height: int = DEFAULT_HEIGHT,
        fps: int = DEFAULT_FPS,
        backends: Optional[list[int]] = None,
    ):
        self.device_index = device_index
        self.width, self.height, self.fps = width, height, fps
        self.backends = camera_backends() if backends is None else backends
        self._cap: Optional[cv2.VideoCapture] = None

    def open(self) -> dict:
        cap = None
        for backend in self.backends:
            cap = cv2.VideoCapture(self.device_index, backend)
            if cap.isOpened():
                break
            cap.release()
            cap = None
        if cap is None:
            raise CameraError(f"No camera found at device {self.device_index}.")
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        cap.set(cv2.CAP_PROP_FPS, self.fps)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._cap = cap
        return {
            "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "fps_reported": float(cap.get(cv2.CAP_PROP_FPS)),
            "fourcc": fourcc_text(cap.get(cv2.CAP_PROP_FOURCC)),
        }

    def read(self) -> tuple[bool, Optional[np.ndarray]]:
        if self._cap is None:
            return False, None
        ok, frame = self._cap.read()
        return ok, frame if ok else None

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None


class ScriptedFrames:
    """Frame source for tests and demos: plays frames from an iterator.

    ``on_read`` is called before each frame is returned (tests use it to set
    a fake clock to the frame's time). When the frames run out, reads fail.
    """

    def __init__(self, frames: Iterator[np.ndarray], on_read: Optional[Callable[[int], None]] = None, info: Optional[dict] = None, fail_open: bool = False):
        self._frames = frames
        self._on_read = on_read
        self._count = 0
        self._info = info or {"width": DEFAULT_WIDTH, "height": DEFAULT_HEIGHT, "fps_reported": 100.0, "fourcc": "MJPG"}
        self._fail_open = fail_open
        self.closed = False

    def open(self) -> dict:
        if self._fail_open:
            raise CameraError("No camera found at device 0.")
        return dict(self._info)

    def read(self) -> tuple[bool, Optional[np.ndarray]]:
        frame = next(self._frames, None)
        if frame is None:
            return False, None
        if self._on_read is not None:
            self._on_read(self._count)
        self._count += 1
        return True, frame

    def close(self) -> None:
        self.closed = True
