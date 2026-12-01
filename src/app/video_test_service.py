"""Video Test Service (VT-02 to VT-10): keeps the uploaded video and runs the test in a thread."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import AsyncIterator, Callable, Optional, Sequence

import cv2

from camera.color_id import ColorDetector, ColorProfile
from camera.color_id import empty_track_image
from camera.light_gate import LightGate
from camera.geometry import Line
from camera.settings import CameraSettings
from camera.video_test import ALLOWED_SUFFIXES, VideoInfo, VideoTestError, analyze_frames, probe, read_video

MAX_BYTES = 4 * 1024**3  # VR-08
EMPTY, READY, RUNNING, DONE, ERROR = "empty", "ready", "running", "done", "error"


class VideoTestService:
    def __init__(self, folder: Path, max_bytes: int = MAX_BYTES) -> None:
        self.folder = Path(folder)
        self.max_bytes = max_bytes
        self._lock = threading.Lock()
        self._state = EMPTY
        self._message = ""
        self._name = ""
        self._path: Optional[Path] = None
        self._info: Optional[VideoInfo] = None
        self._first_jpeg: Optional[bytes] = None
        self._first_frame = None
        self._done = 0
        self._report: Optional[dict] = None
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._mode = "tag"

    # ----- upload (VT-02, VT-03, VT-10) --------------------------------

    async def receive(self, filename: str, chunks: AsyncIterator[bytes], to_thread: Callable) -> dict:
        suffix = Path(filename).suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            raise VideoTestError("Choose a video file (.MOV, .MP4 or .M4V).")
        self.cancel()
        self.folder.mkdir(parents=True, exist_ok=True)
        for old in self.folder.glob("video.*"):
            old.unlink()
        path = self.folder / f"video{suffix}"
        size = 0
        try:
            with open(path, "wb") as f:
                async for chunk in chunks:
                    size += len(chunk)
                    if size > self.max_bytes:
                        raise VideoTestError("This video is larger than 4 GB. Film a shorter clip.")
                    f.write(chunk)
            if size == 0:
                raise VideoTestError("The file is empty.")
            info, frame = await to_thread(probe, path)
        except Exception:
            path.unlink(missing_ok=True)
            with self._lock:
                self._reset()
            raise
        ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        with self._lock:
            self._reset()
            self._state, self._name, self._path, self._info = READY, Path(filename).name, path, info
            self._first_jpeg = jpeg.tobytes() if ok else None
            self._first_frame = frame
        return self.status()

    def _reset(self) -> None:
        self._state, self._message, self._name = EMPTY, "", ""
        self._path = self._info = self._first_jpeg = self._report = None
        self._first_frame = None
        self._done = 0

    def first_frame_jpeg(self) -> Optional[bytes]:
        return self._first_jpeg

    # ----- run (VT-05, VT-06, VR-01) ------------------------------------

    def run(
        self,
        line_start: Optional[tuple[float, float]],
        line_end: Optional[tuple[float, float]],
        direction: int,
        tag_size_mm: float,
        id_mode: str = "tag",
        cars: Sequence[tuple[int, ColorProfile]] = (),
    ) -> dict:
        with self._lock:
            if self._path is None or self._info is None:
                raise VideoTestError("Choose a video first.")
            if self._state == RUNNING:
                raise VideoTestError("The test is already running.")
        if line_start is None or line_end is None:
            raise VideoTestError("Click the start and the end of the line on the image first.")
        CameraSettings(
            line_start=line_start, line_end=line_end, direction=direction, tag_size_mm=tag_size_mm, id_mode=id_mode
        ).validate()
        if id_mode in ("color", "gate") and not cars:
            raise VideoTestError("This mode needs learned cars: teach them in Camera setup, Car colors.")

        info, path = self._info, self._path
        line = Line(line_start[0] * info.width, line_start[1] * info.height,
                    line_end[0] * info.width, line_end[1] * info.height, direction)
        self._stop = threading.Event()
        with self._lock:
            self._state, self._message, self._report, self._done = RUNNING, "", None, 0
            self._mode = id_mode
        if id_mode == "gate":
            # LG-12: the clip's first frame is its empty track (start filming before a car is in view)
            empty = empty_track_image(self._first_frame) if self._first_frame is not None else None
            detector = LightGate(lambda: list(cars), empty_track=lambda: empty)
        elif id_mode == "color":
            detector = ColorDetector(lambda: list(cars))
        else:
            detector = None
        self._thread = threading.Thread(
            target=self._work, args=(path, info, line, tag_size_mm, detector, self._stop), name="video-test", daemon=True
        )
        self._thread.start()
        return self.status()

    def _work(self, path: Path, info: VideoInfo, line: Line, tag_size_mm: float, detector, stop: threading.Event) -> None:
        def progress(count: int) -> None:
            self._done = count

        try:
            report = analyze_frames(read_video(path, info.fps), line, tag_size_mm, progress, stop.is_set, detector)
        except Exception as e:  # show the problem instead of a stuck progress bar
            with self._lock:
                if not stop.is_set():
                    self._state, self._message = ERROR, f"The test stopped: {e}"
            return
        with self._lock:
            if stop.is_set():
                return
            if report["frames_processed"] == 0:
                self._state, self._message = ERROR, "No frames could be read from this video."
            else:
                self._state, self._report = DONE, report

    def cancel(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=5)
        self._thread = None

    def close(self) -> None:
        self.cancel()

    # ----- status (VT-06, VT-08, VT-09) ----------------------------------

    def status(self) -> dict:
        with self._lock:
            info = self._info.to_dict() if self._info else None
            total = self._info.frames if self._info else 0
            return {
                "state": self._state,
                "message": self._message,
                "file": self._name,
                "video": info,
                "frames_done": self._done,
                "frames_total": total,
                "report": self._report,
                "id_mode": self._mode,
            }
