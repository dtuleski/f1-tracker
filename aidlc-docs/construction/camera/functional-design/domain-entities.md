# Domain Entities: Unit 3 Camera and Tags

Image coordinates are pixels with (0, 0) at the top-left of the full camera frame. Saved line points are stored as fractions of width and height (0 to 1) so they survive a resolution change. Times are seconds on the shared Clock.

## CameraSettings (saved in `data/settings.json` under `camera`)

| Field | Type | Default | Rule |
|---|---|---|---|
| device_index | integer | 0 | 0 to 9; which USB camera macOS lists |
| line_start | (x, y) fractions | none | Both set together with line_end |
| line_end | (x, y) fractions | none | Must be at least 5% of the frame width away from line_start |
| direction | +1 or -1 | +1 | Which side of the line cars drive toward |
| roi_margin_px | integer | 150 | 40 to 400; how far either side of the line to look for tags |
| tag_size_mm | number | 15 | 10 to 25; printed black square size |

## TagDetection (one tag found in one frame)

| Field | Meaning |
|---|---|
| tag_id | 0 to 34 (tag25h9) |
| center | (x, y) pixels in the full frame |
| corners | four (x, y) pixels |
| frame_time | capture time of the frame |

## TagTrack (per tag, kept by the Line Crossing Detector)

| Field | Meaning |
|---|---|
| tag_id | |
| side | NEGATIVE (before the line), POSITIVE (after) or UNKNOWN |
| last_time | frame time of the last detection |
| last_distance | signed distance to the line at the last detection, in pixels (positive = after the line, in race direction) |
| frames_this_pass | frames the tag was seen in since it was last on the far side |

## LineCrossing (output)
A `CrossingEvent(tag_id, time, origin=camera)` from Unit 1, plus `frames_seen` for the setup screen.

## CameraStatus (shown in setup and state)

| Field | Meaning |
|---|---|
| state | closed, opening, running, disconnected, error |
| device_index | |
| width, height | actual frame size |
| fps_requested, fps_measured | 100 requested; measured over the last 2 seconds |
| processing_ms | average detection time per frame over the last 2 seconds |
| frames | frames read since opening |
| seen | tag ID to last seen time |
| last_pass_frames | tag ID to frames seen during its last crossing |
| message | readable error or warning |

## TagSheet (printable page)

| Field | Meaning |
|---|---|
| cars | registered cars with tag IDs |
| tag_size_mm | black square size |
| cell_mm | tag_size_mm / 7 |
| card_mm | tag_size_mm + 2 cells (white border) |
