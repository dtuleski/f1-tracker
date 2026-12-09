"""Camera check tool: ``PYTHONPATH=src .venv/bin/python -m camera.check [device] [seconds]``
(on Windows: ``.venv\\Scripts\\python.exe -m camera.check`` with PYTHONPATH set to src).

Opens the camera the way the app does and prints what it really delivers:
resolution, video format, measured frame rate, detection time per frame and
the tags it sees. Use it the first time the camera is plugged in.
"""

from __future__ import annotations

import sys
import time

from race_engine import SystemClock

from .camera_source import CameraSource
from .settings import CameraSettings


def main(argv: list[str]) -> int:
    device = int(argv[1]) if len(argv) > 1 else 0
    seconds = float(argv[2]) if len(argv) > 2 else 10.0
    camera = CameraSource(SystemClock(), settings=lambda: CameraSettings(device_index=device))
    print(f"Opening camera {device} (asking for MJPG 1280x800 at 100 fps) ...")
    camera.open(device)
    end = time.monotonic() + seconds
    try:
        while time.monotonic() < end:
            time.sleep(1.0)
            s = camera.camera_status()
            if s["state"] != "running":
                print(f"  state: {s['state']}  {s['message']}")
                continue
            print(
                f"  {s['width']}x{s['height']} {s['fourcc']}  fps {s['fps_measured']:>6}  "
                f"detect {s['processing_ms']} ms/frame  tags seen: {s['seen_tags'] or 'none'}"
            )
    finally:
        camera.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
