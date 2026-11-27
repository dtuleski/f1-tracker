# Code Summary: Unit 3 Camera and Tags

Generated under the user's blanket approval ("approve them all").

## Files Created

### Source (`src/camera/`)
| File | Purpose | Rules |
|---|---|---|
| `constants.py` | tag25h9, IDs 0-34, default 1280x800 at 100 fps (no OpenCV import) | CR-01 |
| `tags.py` | Tag dictionary, 7x7 bit pattern, tag image for tests | CR-01 |
| `tag_sheet.py` | A4 SVG in millimetres, cut line, labels | CR-03, CR-04 |
| `settings.py` | CameraSettings with validation and dict conversion | domain entity |
| `geometry.py` | Line from saved fractions, signed distance, segment extent, search box | CR-13, CR-20, CR-21 |
| `line_crossing.py` | Per-tag tracks, hysteresis, interpolated time, gap reset, duplicates, frames per pass | CR-22 to CR-29 |
| `detector.py` | Grayscale, search box, OpenCV ArucoDetector with tag25h9 | CR-12, CR-13 |
| `capture.py` | OpenCV AVFoundation camera (MJPG 1280x800 at 100 fps) and a scripted frame source for tests | CR-10, CR-11 |
| `camera_source.py` | Background thread, status, preview JPEG, disconnect and reopen, thread-safe handoff to the event loop | CR-14 to CR-16, CR-32 |
| `check.py` | `python -m camera.check [device] [seconds]` | Risk check for the real camera |

### App changes (`src/app/`)
- `setup_store.py`: tag IDs 0-34, `suggest_tag_id`, camera settings as `CameraSettings`
- `session_service.py`: `sources`, `use_source` (CR-30, CR-31), camera status in state
- `server.py`: `/api/source`, `/api/camera/open|close|status|settings|preview.mjpg`, `/api/cars/suggest-tag`, `/tags` page
- `__main__.py`: camera source built alongside the simulator, labels from the garage
- `static/`: Camera Setup screen, source buttons, camera warning on the timing screen, tag ID 0-34 with suggestion, tag sheet links
- `requirements.txt`: opencv-python 5.1.0.95

### Tests (`tests/camera/`, `tests/app/test_camera_api_examples.py`)
| File | Kind | Covers |
|---|---|---|
| `camera_helpers.py` | Synthetic frames with tags | |
| `test_geometry_examples.py` | Example | CR-13, CR-20, CR-21, settings validation |
| `test_line_crossing_examples.py` | Example | Worked example, missed frame, once per pass, reverse, gap, outside segment, jitter, side by side, duplicates, frames per pass |
| `test_line_crossing_properties.py` | Property | TP-C1 (exact interpolated time for straight passes), TP-C2, TP-C3 (against a reference model), TP-C4 |
| `test_detector_examples.py` | Example | Detection, side by side, search box, color frames, tag pattern |
| `test_detector_properties.py` | Property | TP-C5 render-and-detect round-trip, TP-C6 settings round-trip |
| `test_camera_source_examples.py` | Example | Full pipeline on synthetic frames (crossing within 3 ms of the true time), two cars, preview-only mode, no line, thread with disconnect and reopen, open failure, endless frames |
| `test_tag_sheet_examples.py` | Example | A4 in mm, true cell size, escaped labels, size limits |
| `tests/app/test_camera_api_examples.py` | Example | Open, preview, seen tags, missing camera message, settings validation, source switching rules, crossing handoff from the camera thread into a race, tag sheet page, page test IDs |

Result: 199 tests pass in about 10 seconds (`./test.sh`), three runs in a row and with random seeds. Smoke run: the page, `/tags` and camera status answer; selecting the camera before opening it gives a readable message. The real camera was not opened during the smoke run.

## Deviations
- Tag IDs are limited to 0-34 everywhere, so test cars and helpers using tag 81 were changed.
- Detection uses sub-pixel corner refinement (faster than AprilTag refinement); swap in `detector.py` if the real test shows corner jitter.
- Added a hint on the Camera Setup screen that camera 0 is usually the built-in FaceTime camera.

## Not Verified Yet (needs the Arducam)
- Real frame rate through macOS AVFoundation (target 100 fps)
- Tag reading on moving 1:41 cars at your lighting
- Whether MJPG compression softens 15 mm tags

## PBT Compliance (partial mode)
| Rule | Status |
|---|---|
| PBT-02 | Compliant: TP-C5, TP-C6 |
| PBT-03 | Compliant: TP-C1 to TP-C4 |
| PBT-07 | Compliant: generators for lines, passes, distance sequences, tag IDs and sizes, settings |
| PBT-08 | Compliant: same Hypothesis profiles; `ci` derandomized |
| PBT-09 | Compliant: Hypothesis |
