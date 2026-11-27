# Performance Test Instructions

Load testing does not apply: one user, one MacBook, up to 4 cars. What matters is that timing keeps up with the camera and the screen updates quickly.

## Requirements and How They Are Checked

| ID | Requirement | Check | Result so far |
|---|---|---|---|
| NFR-P1 | Standings recalculated in under 5 ms (4 cars, 100 laps) | `tests/race_engine/test_performance.py` (automated) | Passes |
| NFR-P2 | Screen updates within 0.2 s of a crossing | Live updates are pushed right after each event; manual check below | To check in the browser |
| NFR-P3 | Each camera frame processed before the next (about 10 ms at 100 fps) | `camera.check` prints detection time; synthetic frames measured 0.6 to 2 ms | To confirm with the real camera |
| NFR-P4 | Crossing time within about one frame | `test_tag_crossing_through_full_pipeline`: within 3 ms of the true time on synthetic frames | Passes on synthetic frames |
| NFR-P5 | Start light steps within 50 ms | Manual check below | To check in the browser |

## Camera Check (when the Arducam arrives)
```bash
PYTHONPATH=src .venv/bin/python -m camera.check 1 15
```
- **Expected**: `1280x800 MJPG`, fps close to 100, detection a few ms per frame.
- **If fps is far below 100**: macOS may be ignoring the requested format. Note the numbers; a different capture path (FFmpeg avfoundation) is the next step.
- **If detection time is above 10 ms**: save a start/finish line first (the search strip is much smaller than the full frame), then check again.

## Manual Screen Checks
1. Run a simulated race in keyboard mode; press `1` and watch the tower: it should change at once.
2. Start the lights with a stopwatch app on a phone: five lights one second apart, then lights out 0.2 to 3 s later.
