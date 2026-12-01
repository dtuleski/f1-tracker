"""Camera crossing source (component C3a, CR-10 to CR-16, CR-32).

A background thread reads frames, finds tags in the search box around the
line and feeds the Line Crossing Detector. Crossings are handed to the
server's event loop thread-safely. The thread also keeps status (frame rate,
processing time, tags seen) and a preview image for the setup screen.
"""

from __future__ import annotations

import asyncio
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Optional, Sequence

import cv2
import numpy as np

from race_engine import Car, Clock, SessionType

from .capture import CameraError, FrameSource, OpenCVCamera
from .light_gate import CarLook, LightGate, learn_look
from .color_id import (
    ColorDetector,
    ColorProfile,
    ColorSetupError,
    SamePassFilter,
    empty_track_image,
    has_color,
    learn_profile,
)
from .detector import TagDetector, to_gray
from .geometry import Line, line_from_settings, search_box
from .line_crossing import LineCrossing, LineCrossingDetector, TagDetection
from .settings import CameraSettings

CLOSED, OPENING, RUNNING, DISCONNECTED, ERROR = "closed", "opening", "running", "disconnected", "error"

PREVIEW_INTERVAL_S = 0.1
REOPEN_INTERVAL_S = 2.0
FAIL_AFTER_S = 1.0
STATS_WINDOW_S = 2.0
SEEN_WINDOW_S = 3.0


@dataclass(frozen=True)
class CameraSourceStatus:
    """Same shape as the app's SourceStatus."""

    kind: str
    running: bool
    detail: dict = field(default_factory=dict)


class CameraSource:
    kind = "camera"

    def __init__(
        self,
        clock: Clock,
        settings: Callable[[], CameraSettings],
        make_frame_source: Callable[[int], FrameSource] = OpenCVCamera,
        labels: Callable[[], dict[int, str]] = dict,
        color_cars: Callable[[], Sequence[tuple[int, ColorProfile]]] = list,
        empty_track: Callable[[], Optional[np.ndarray]] = lambda: None,
        gate_cars: Callable[[], Sequence[tuple[int, CarLook]]] = list,
        preview_interval: float = PREVIEW_INTERVAL_S,
        reopen_interval: float = REOPEN_INTERVAL_S,
        fail_after: float = FAIL_AFTER_S,
    ) -> None:
        self._clock = clock
        self._settings_provider = settings
        self._make = make_frame_source
        self._labels = labels
        self._preview_interval = preview_interval
        self._reopen_interval = reopen_interval
        self._fail_after = fail_after

        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._handler: Optional[Callable] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

        self._detector = TagDetector()
        self._empty_track = empty_track
        self._color = ColorDetector(color_cars, empty_track=empty_track)
        self._same_pass = SamePassFilter()
        self._gate = LightGate(gate_cars, empty_track=empty_track)
        self._mode_message = ""
        self._latest: Optional[tuple[np.ndarray, Optional[Line], tuple[int, int, int, int]]] = None
        self._crossings = LineCrossingDetector()
        self._settings = CameraSettings()
        self._line: Optional[Line] = None
        self._size: Optional[tuple[int, int]] = None

        self._state = CLOSED
        self._message = ""
        self._info: dict = {}
        self._device: Optional[int] = None
        self._frame_times: deque[float] = deque()
        self._processing: deque[tuple[float, float]] = deque()
        self._frames = 0
        self._seen: dict[int, float] = {}
        self._last_pass: dict[int, int] = {}
        self._last_detections: list[TagDetection] = []
        self._preview: Optional[bytes] = None
        self._last_preview = 0.0

    # ----- CrossingSource -------------------------------------------------

    def attach_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def start(self, on_crossing) -> None:
        self._handler = on_crossing

    def stop(self) -> None:
        self._handler = None

    def status(self) -> "CameraSourceStatus":
        return CameraSourceStatus(kind=self.kind, running=self._state == RUNNING, detail={"camera_state": self._state})

    def session_started(self, time: float, cars: Sequence[Car], session_type: SessionType) -> None:
        pass

    def session_ended(self) -> None:
        pass

    # ----- camera control -------------------------------------------------

    @property
    def state(self) -> str:
        return self._state

    def open(self, device_index: Optional[int] = None) -> None:
        self.close()
        self.configure(self._settings_provider())
        self._device = self._settings.device_index if device_index is None else device_index
        self._stop.clear()
        self._state, self._message = OPENING, ""
        self._thread = threading.Thread(target=self._run, name="camera", daemon=True)
        self._thread.start()

    def close(self) -> None:
        if self._thread is not None:
            self._stop.set()
            self._thread.join(timeout=3.0)
            self._thread = None
        self._state, self._message = CLOSED, ""
        self._preview = None

    def configure(self, settings: CameraSettings) -> None:
        with self._lock:
            self._settings = settings
            self._line = line_from_settings(settings, *self._size) if self._size else None
            self._crossings.configure(self._line)
            self._same_pass.clear()
            self._gate.reset()

    def _latest_frame(self) -> np.ndarray:
        latest = self._latest
        if self._state != RUNNING or latest is None:
            raise ColorSetupError("Open the camera first.")
        return latest[0]

    def learn_color(self, box: tuple[float, float, float, float]) -> ColorProfile:
        """CC-18: learn a car's colors from the box drawn around it (fractions of the image)."""
        frame = self._latest_frame()
        h, w = frame.shape[:2]
        fx0, fy0, fx1, fy1 = box
        region = (int(min(fx0, fx1) * w), int(min(fy0, fy1) * h), int(max(fx0, fx1) * w), int(max(fy0, fy1) * h))
        if region[2] - region[0] < 10 or region[3] - region[1] < 10:
            raise ColorSetupError("Draw a bigger box around the car.")
        return learn_profile(frame, region, self._empty_track())

    def learn_look(self, box: tuple[float, float, float, float]) -> CarLook:
        """LG-02: learn a whole car from the box drawn around it (fractions of the image)."""
        frame = self._latest_frame()
        h, w = frame.shape[:2]
        fx0, fy0, fx1, fy1 = box
        region = (int(min(fx0, fx1) * w), int(min(fy0, fy1) * h), int(max(fx0, fx1) * w), int(max(fy0, fy1) * h))
        if region[2] - region[0] < 10 or region[3] - region[1] < 10:
            raise ColorSetupError("Draw a bigger box around the car.")
        with self._lock:
            line = self._line
        return learn_look(frame, region, self._empty_track(), line)

    def learn_empty_track(self) -> np.ndarray:
        """CC-17: the latest frame, as the look of the empty track."""
        return empty_track_image(self._latest_frame())

    def colors_changed(self) -> None:
        self._color.refresh()
        self._gate.refresh()

    def preview_jpeg(self) -> Optional[bytes]:
        return self._preview

    def camera_status(self) -> dict:
        now = self._clock.now()
        with self._lock:
            times = list(self._frame_times)
            processing = [ms for _, ms in self._processing]
            seen = {tag: t for tag, t in self._seen.items() if now - t <= SEEN_WINDOW_S}
            last_pass = dict(self._last_pass)
        fps = (len(times) - 1) / (times[-1] - times[0]) if len(times) > 1 and times[-1] > times[0] else 0.0
        return {
            "state": self._state,
            "message": self._message,
            "device_index": self._device,
            "width": self._info.get("width"),
            "height": self._info.get("height"),
            "fourcc": self._info.get("fourcc"),
            "fps_measured": round(fps, 1),
            "processing_ms": round(sum(processing) / len(processing), 2) if processing else None,
            "frames": self._frames,
            "seen_tags": sorted(seen),
            "last_pass_frames": {str(k): v for k, v in last_pass.items()},
            "has_line": self._line is not None,
            "id_mode": self._settings.id_mode,
            "mode_message": self._mode_message,
        }

    # ----- processing (also called directly by tests) --------------------

    def process_frame(self, frame: np.ndarray, frame_time: float) -> list[LineCrossing]:
        gray = to_gray(frame)
        height, width = gray.shape[:2]
        with self._lock:
            if self._size != (width, height):
                self._size = (width, height)
                self._line = line_from_settings(self._settings, width, height)
                self._crossings.configure(self._line)
            line, margin = self._line, self._settings.roi_margin_px
            color_mode = self._settings.id_mode == "color"
            gate_mode = self._settings.id_mode == "gate"
        box = search_box(line, margin, width, height)
        self._latest = (frame, line, box)
        started = time.perf_counter()
        crossings: Optional[list[LineCrossing]] = None
        if gate_mode:  # LG-01: the gate finds, times and names cars itself
            try:
                crossings = self._gate.update(frame, frame_time, line)
                detections = list(self._gate.seen)
                self._mode_message = self._gate.warning
            except ColorSetupError as e:
                crossings, detections, self._mode_message = [], [], str(e)
        elif color_mode:  # CC-03
            try:
                detections = self._color.detect(frame, frame_time, box, line)
                self._mode_message = self._color.warning
            except ColorSetupError as e:
                detections, self._mode_message = [], str(e)
        else:
            detections = self._detector.detect(gray, frame_time, box)
            self._mode_message = ""
        with self._lock:
            if crossings is None:
                crossings = self._crossings.update(detections)
            if color_mode:  # CC-19
                crossings = self._same_pass.update(crossings, frame_time)
            elapsed_ms = (time.perf_counter() - started) * 1000
            self._frames += 1
            self._frame_times.append(frame_time)
            self._processing.append((frame_time, elapsed_ms))
            while self._frame_times and frame_time - self._frame_times[0] > STATS_WINDOW_S:
                self._frame_times.popleft()
            while self._processing and frame_time - self._processing[0][0] > STATS_WINDOW_S:
                self._processing.popleft()
            for d in detections:
                self._seen[d.tag_id] = frame_time
            for c in crossings:
                self._last_pass[c.event.tag_id] = c.frames_seen
            self._last_detections = detections
        for c in crossings:
            self._emit(c)
        if frame_time - self._last_preview >= self._preview_interval:
            self._last_preview = frame_time
            base = frame if (color_mode or gate_mode) and has_color(frame) else gray
            self._preview = self._render_preview(base, line, box, detections)
        return crossings

    def _emit(self, crossing: LineCrossing) -> None:
        handler = self._handler
        if handler is None:
            return  # setup preview only (CR-32)
        if self._loop is not None and self._loop.is_running():
            self._loop.call_soon_threadsafe(handler, crossing.event)
        else:
            handler(crossing.event)

    def _render_preview(self, base, line, box, detections) -> bytes:
        image = base.copy() if has_color(base) else cv2.cvtColor(base, cv2.COLOR_GRAY2BGR)
        labels = self._labels()
        x0, y0, x1, y1 = box
        cv2.rectangle(image, (x0, y0), (x1 - 1, y1 - 1), (80, 80, 80), 1)
        if line is not None:
            a, b = (int(line.ax), int(line.ay)), (int(line.bx), int(line.by))
            cv2.line(image, a, b, (0, 0, 255), 2)
            nx, ny = line.normal()
            mx, my = (line.ax + line.bx) / 2, (line.ay + line.by) / 2
            cv2.arrowedLine(image, (int(mx), int(my)), (int(mx + nx * 60), int(my + ny * 60)), (0, 0, 255), 2, tipLength=0.3)
        for d in detections:
            if d.corners:
                pts = np.array(d.corners, dtype=np.int32).reshape(-1, 1, 2)
                cv2.polylines(image, [pts], True, (0, 255, 0), 2)
            else:  # found by color: mark the centre of the car
                cv2.circle(image, (int(d.center[0]), int(d.center[1])), 14, (0, 255, 0), 3)
            text = labels.get(d.tag_id, f"tag {d.tag_id}")
            cv2.putText(image, text, (int(d.center[0]) + 12, int(d.center[1]) - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 70])
        return jpeg.tobytes() if ok else b""

    # ----- thread ---------------------------------------------------------

    def _run(self) -> None:
        source: Optional[FrameSource] = None
        failing_since: Optional[float] = None
        was_running = False
        while not self._stop.is_set():
            if source is None:
                try:
                    source = self._make(self._device or 0)
                    self._info = source.open()
                    self._state, self._message = RUNNING, ""
                    was_running, failing_since = True, None
                except CameraError as e:
                    source = None
                    self._state = DISCONNECTED if was_running else ERROR
                    self._message = str(e)
                    self._stop.wait(self._reopen_interval)
                    continue
            ok, frame = source.read()
            now = self._clock.now()
            if not ok or frame is None:
                failing_since = failing_since if failing_since is not None else time.monotonic()
                if time.monotonic() - failing_since >= self._fail_after:
                    source.close()
                    source = None
                    self._state = DISCONNECTED
                    self._message = "Camera stopped sending images. Trying to reconnect."
                    self._stop.wait(self._reopen_interval)
                else:
                    self._stop.wait(0.005)
                continue
            failing_since = None
            if self._state != RUNNING:
                self._state, self._message = RUNNING, ""
            try:
                self.process_frame(frame, now)
            except Exception as e:  # keep the thread alive; show the problem
                self._message = f"Frame processing error: {e}"
        if source is not None:
            source.close()
