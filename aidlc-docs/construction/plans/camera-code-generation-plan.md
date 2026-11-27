# Code Generation Plan: Unit 3 Camera and Tags

Single source of truth for Unit 3 code generation. Run under the user's blanket approval.

## Unit Context
- **Workspace root**: /Users/diego.tuleski/dev/f1-tracker
- **Code location**: `src/camera/`, page changes in `src/app/`, tests in `tests/camera/`
- **Stories (primary)**: US-2, US-3, US-4; camera part of US-11
- **Depends on**: Unit 1 (CrossingEvent, Clock), Unit 2 (crossing source interface, Session Service, Setup Store, server, page)
- **Design inputs**: camera functional design (CR-01 to CR-32, TP-C1 to TP-C6), tech-stack-decisions.md (OpenCV 5.1 with AVFoundation, MJPG)

## Steps

### Step 1: Dependencies
- [x] `requirements.txt`: add opencv-python 5.1.0.95 (brings NumPy)

### Step 2: Tags
- [x] `src/camera/tags.py`: tag25h9 dictionary, valid IDs 0 to 34, marker bit pattern, rendering a tag image for tests
- [x] `src/camera/tag_sheet.py`: printable SVG in millimetres (CR-03, CR-04)

### Step 3: Geometry and line crossing
- [x] `src/camera/geometry.py`: line from saved fractions, signed distance, segment extent, search box (CR-13, CR-20, CR-21)
- [x] `src/camera/line_crossing.py`: per-tag tracks, hysteresis, interpolation, gap reset, duplicates, frames per pass (CR-22 to CR-29)

### Step 4: Detection and capture
- [x] `src/camera/detector.py`: grayscale, search box, ArucoDetector with AprilTag corner refinement (CR-12, CR-13)
- [x] `src/camera/capture.py`: frame source interface; OpenCV camera (MJPG 1280x800 at 100 fps, AVFoundation) and a test frame source (CR-10, CR-11)
- [x] `src/camera/camera_source.py`: background thread, status (fps, processing ms, seen tags, last pass frames), preview JPEG at most 10 per second, disconnect and reopen, crossings handed to the event loop (CR-14 to CR-16, CR-32); implements the crossing source interface
- [x] `src/camera/check.py`: `python -m camera.check` prints resolution, measured fps, processing time and tags seen for 10 seconds

### Step 5: App integration
- [x] `src/app/setup_store.py`: tag IDs 0 to 34 (CR-01), suggested free tag ID (CR-02), camera settings validation and defaults
- [x] `src/app/session_service.py`: switch active source (CR-30, CR-31); camera warning in state
- [x] `src/app/server.py`: camera open, close, status, settings, preview stream, source switch, tag sheet page, suggested tag ID
- [x] `src/app/__main__.py`: build the camera source alongside the simulator
- [x] `src/app/static/`: Camera Setup screen, source buttons, camera warning, tag ID limits and suggestion

### Step 6: Tests
- [x] `tests/camera/test_geometry_examples.py`, `test_line_crossing_examples.py` (worked example, gap, reverse, duplicates, outside segment)
- [x] `tests/camera/test_line_crossing_properties.py`: TP-C1 to TP-C4
- [x] `tests/camera/test_detector_examples.py` and `test_detector_properties.py`: TP-C5, side-by-side tags
- [x] `tests/camera/test_camera_source_examples.py`: synthetic frames of a tag crossing the line through the full pipeline; disconnect and reopen; status
- [x] `tests/camera/test_tag_sheet_examples.py`: true-size layout
- [x] `tests/app/`: updated tag ID limits; camera settings round-trip (TP-C6); source switching rules; camera API with a test frame source

### Step 7: Documentation
- [x] README: camera setup, tag sheet, camera check tool
- [x] `aidlc-docs/construction/camera/code/code-summary.md`

### Step 8: Run
- [x] `./test.sh` passes
- [x] `./run.sh` smoke run: Camera Setup reports "No camera found" cleanly with no camera attached

## Story Traceability
- [x] US-2 Print tag cards
- [x] US-3 Place the camera and the line
- [x] US-4 Check every car's tag
- [x] US-11 camera part: side-by-side tags, once per pass
