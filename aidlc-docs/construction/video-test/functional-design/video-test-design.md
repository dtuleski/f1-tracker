# Slow-Motion Video Test: Requirements and Design

## Why
The Arducam is delayed. Live tests with the iPhone (Continuity Camera, 24 fps, about 1/25 s exposure
indoors) showed tags read while a car stands still but smeared as soon as it moves, so live RC passes
are not counted. iPhone slow motion records 240 fps with a short exposure. Running such a clip through
the same tag and line code shows whether the tags can be read at RC speed before the Arducam arrives.

## Decisions (user, 2026-11-29)
| Question | Answer |
|---|---|
| Scope | A: iPhone slow-motion videos only (not a general video importer) |
| Where | A: in the app, a screen reached from Camera setup, with a report per pass |
| Line | A: clicked on the video's first frame |

## Requirements
- **VT-01** From Camera setup, open "Slow-motion video test".
- **VT-02** Choose a video file (.mov, .mp4, .m4v) from the Mac; it is copied into `data/video-test/`. Only the latest video is kept.
- **VT-03** After upload, show size, frame rate, length and the first frame.
- **VT-04** If the frame rate is below 100 fps, warn that it looks like a normal-speed copy and explain how to send the original (AirDrop, Options, All Photos Data). The test can still run.
- **VT-05** Click the start and end of the line on the first frame; flip the direction; the red arrow shows where cars go. Enter the tag size in mm (default 25).
- **VT-06** Run the test. Progress is shown. The test never sends crossings to a session.
- **VT-07** The test can't start while a session is running (it competes for the CPU with live timing).
- **VT-08** Report one row per pass: car, time in the video, counted or not, frames the tag was read in out of the frames the pass lasted, longest run of missed frames, tag size in pixels, fastest speed at which the tag was read.
- **VT-09** Summary: passes counted out of passes seen.
- **VT-10** Uploading a new video cancels a running test and replaces the old file.

## Rules
- **VR-01** Same code as live: `TagDetector`, `LineCrossingDetector` (including CR-21 extent, CR-23 direction, CR-25 gap of 1.5 s).
- **VR-02** Tags are searched in the whole frame (the live search margin is in pixels of the live camera and does not apply to other sizes).
- **VR-03** Frame time is the video timestamp; if the file has none, frame number divided by frame rate.
- **VR-04** A pass is the run of reads of one tag with no gap over 1.5 s (same as CR-25). A crossing belongs to the pass in which it happens.
- **VR-05** Frames spanned = last read frame - first read frame + 1. Longest gap = most frames in a row without a read inside the pass.
- **VR-06** Tag size = median of the read tag's side length in pixels.
- **VR-07** Fastest read speed = highest speed between two reads at least 0.02 s apart, converted with pixels per mm = tag size in px / tag size in mm. Shown only when the pass has reads that far apart.
- **VR-08** Accepted files: .mov, .mp4, .m4v, up to 4 GB. A file OpenCV can't open or read gives a readable error.

## Components
| Part | File | Role |
|---|---|---|
| Pass tracker and analysis | `src/camera/video_test.py` | `probe`, `PassTracker`, `analyze_frames`, `read_video` |
| Video test service | `src/app/video_test_service.py` | stores the file, runs the analysis in a thread, progress and report |
| API | `src/app/server.py` | `POST /api/video-test/upload`, `GET /api/video-test/frame.jpg`, `POST /api/video-test/run`, `GET /api/video-test/status` |
| Screen | `src/app/static/` | "Slow-motion video test" screen |

## State
```mermaid
stateDiagram-v2
    [*] --> empty
    empty --> ready: upload
    ready --> running: run
    running --> done: all frames read
    running --> error: video can't be read
    done --> running: run again
    error --> running: run again
    ready --> ready: upload
    running --> ready: upload (cancels)
    done --> ready: upload
```
Text: no video, then ready after an upload; run moves to running; it ends in done or error. A new upload always returns to ready and cancels a running test.
