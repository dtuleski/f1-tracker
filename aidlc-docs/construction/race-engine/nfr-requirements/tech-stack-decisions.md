# Tech Stack Decisions (whole app)

Decided in the Unit 1 NFR Requirements plan: Q1 A (Python + plain web page), Q2 A (keep code and setup as simple as possible, applied as default), Q4 A (race log written to disk as it goes).

Package versions below are the latest on PyPI as of 2026-11-27 and are pinned during Code Generation after an install check on the MacBook.

## Runtime

| Area | Choice | Why |
|---|---|---|
| Language | Python 3.11 (already installed, macOS arm64) | Best camera and AprilTag support; one language for engine, camera and server |
| Race engine | Python standard library only (dataclasses, typing) | No dependencies; easy to test; matches the "engine depends on nothing" design |
| Camera capture | OpenCV (`opencv-python`, 5.1.x) with the macOS AVFoundation backend, MJPG at 1280x800 | Standard way to read UVC cameras; the OV9281 reaches 100 fps only in MJPG |
| AprilTag detection | OpenCV's built-in AprilTag dictionaries (ArUco module) first; `pupil-apriltags` as fallback if detection on small tags is not good enough | Avoids a second library unless the real test shows it is needed. Tag family is chosen in Unit 3 Functional Design |
| Image arrays | NumPy (comes with OpenCV) | Required by OpenCV |
| Web server | FastAPI (0.165.x) on Uvicorn (0.54.x) | Small, well known; built-in WebSocket support for live snapshots; serves static files and the camera preview stream |
| Live updates | WebSocket: server pushes a snapshot after every event | Meets the 0.2 s update target; reconnecting page gets the current snapshot |
| Camera preview | MJPEG over HTTP (multipart image stream) | Shows in a plain `<img>` tag; no video player needed |
| Browser UI | Plain HTML, CSS and JavaScript, no framework, no build step | Simplest to run and tweak (Q2 A); nothing to compile |
| Tag sheet | SVG page with sizes in millimetres, generated in Python from OpenCV tag images | Prints at true size from the browser at 100% scale |
| Storage | JSON files in `data/` (standard library `json`) | Human-readable; Python writes and reads floats exactly, which the round-trip property (TP-01) needs |
| Crash-safe race log | One JSON-lines file per session in `data/sessions/`, one line per event, flushed on every write | Q4 A: an interrupted session can be rebuilt by replaying its log |
| Environment | Virtual environment in `.venv/`, dependencies in `requirements.txt` | Standard and simple |
| Start command | `./run.sh` at the project root: creates `.venv` and installs on first run, then starts the app and opens the browser | One command (FR-16, US-17) |
| Network | Server binds to 127.0.0.1 only | Local only (NFR) |

## Testing

| Area | Choice | Why |
|---|---|---|
| Test runner | pytest (9.2.x) | Standard for Python |
| Property-based testing (PBT-09) | Hypothesis (6.170.x) | Custom strategies for domain types, automatic shrinking, seed-based reproduction, runs inside pytest |
| Seeds and reproduction (PBT-08) | Hypothesis prints the failing example and a reproduction decorator on failure. A `ci` profile runs derandomized (fixed seed) and is the default for `./test.sh` | There is no CI service; `./test.sh` is the pipeline and always runs the property tests |
| Generators (PBT-07) | Shared strategies in `tests/race_engine/engine_strategies.py` (cars, settings, race logs, qualifying logs, results) | Reused across tests |
| Test separation (PBT-10, advisory) | Example tests in `test_*_examples.py`, property tests in `test_*_properties.py` | Clear which is which |
| Test command | `./test.sh` | One command |

## Not Used (and why)
- **Frontend framework (React, Vue)**: needs a build step; screens are simple enough without one.
- **Database**: a few small JSON files are enough.
- **Pydantic in the race engine**: the engine stays standard-library only. FastAPI's request models live in the app unit.
- **Separate camera process**: Application Design Q3 A keeps everything in one program.

## Risks Carried to Unit 3
- OpenCV's AVFoundation backend on macOS may ignore requested frame rate or MJPG format. Check measured fps first; if it is low, try another capture path (for example FFmpeg's avfoundation input).
- Confirm the AprilTag dictionaries are present in OpenCV 5.1's Python package; otherwise use `pupil-apriltags`.
