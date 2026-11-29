# Code Summary: Slow-Motion Video Test

| File | What it does |
|---|---|
| `src/camera/video_test.py` | `probe` (size, fps, first frame, slow-motion warning), `read_video` (frames with video timestamps), `PassTracker` (passes, frames read, longest miss, tag size, fastest read speed), `analyze_frames` (live `TagDetector` and `LineCrossingDetector` on every frame) |
| `src/app/video_test_service.py` | Keeps the latest upload in `data/video-test/`, runs the test in a thread, reports progress and the result; a new upload cancels a running test |
| `src/app/server.py` | `POST /api/video-test/upload`, `GET /api/video-test/frame.jpg`, `POST /api/video-test/run` (refused while a session is running), `GET /api/video-test/status` |
| `src/app/static/index.html`, `app.js`, `app.css` | "Slow-motion video test" screen from Camera setup: file choice, line and arrow drawn over the first frame, progress, report table |
| `tests/camera/test_video_test_examples.py` | Full pass, missed frames, wrong direction, two passes, single read, stop, real 240 fps and 30 fps files, non-video file |
| `tests/camera/test_video_test_properties.py` | Report invariants for random speeds, frame rates, dropped frames and pauses (PBT-03) |
| `tests/app/test_video_test_api_examples.py` | Upload, first frame, run and report, direction, no laps reach a session, refused during a session, readable errors, warning, replacement |

Checked by hand: a 1920x1080 HEVC .MOV at 240 fps (made with `avconvert`) uploads through the running server and 1200 frames are tested in about 5 s.
