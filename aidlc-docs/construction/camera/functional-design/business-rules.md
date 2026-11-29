# Business Rules: Unit 3 Camera and Tags

Decisions: camera-functional-design-plan.md (defaults under blanket approval).

## Tags

- **CR-01 Family**: AprilTag tag25h9. Valid tag IDs are 0 to 34. The garage refuses other IDs (replaces the Unit 2 limit of 586).
- **CR-02 Suggested ID**: when adding a car, the garage suggests the lowest free tag ID.
- **CR-03 Printed size**: default 15 mm black square, 10 to 25 mm allowed. Each card has a white border one cell wide (cell = size / 7) and a thin cut line. The car number and driver code are printed outside the cut line, so the card itself stays clean.
- **CR-04 True size**: the sheet is laid out in millimetres; printed at 100% scale, the black square measures the chosen size.

## Camera

- **CR-10 Open**: open camera `device_index` with the macOS AVFoundation backend, asking for MJPG, 1280x800, 100 fps. Report what the camera actually delivers.
- **CR-11 Frame time**: each frame's time is the Clock time when the frame was read. The constant delay between capture and read is the same for every lap, so lap times are not affected.
- **CR-12 Grayscale**: frames are converted to grayscale before detection (the sensor is monochrome).
- **CR-13 Region of interest**: tags are searched only in the box around the line, extended by `roi_margin_px` on every side and clipped to the frame. Without a line, the whole frame is searched (setup only; no crossings).
- **CR-14 Frame rate and timing**: measured frame rate and average processing time are computed over the last 2 seconds.
- **CR-15 Disconnect**: if reading fails for 1 second, the state becomes disconnected, a warning is shown, and the camera is reopened every 2 seconds. The session keeps running (NFR-R3).
- **CR-16 Preview**: an annotated preview image (tags outlined with ID and driver code, line and direction arrow, search box) is produced at most 10 times per second.

## Line Crossing

- **CR-20 Signed distance**: for line A to B, the distance of point P is the 2D cross product of (B - A) and (P - A) divided by the length of A-B, multiplied by `direction`. Positive means past the line in race direction.
- **CR-21 Segment extent**: a detection only counts if its projection onto A-B falls within the segment, extended by 10% of its length at each end.
- **CR-22 Hysteresis**: a tag is on the NEGATIVE side when its distance is at most -3 px and on the POSITIVE side when at least +3 px. Between -3 and +3 its side doesn't change.
- **CR-23 Crossing**: a crossing is reported when a tag's side changes from NEGATIVE to POSITIVE, once per change.
- **CR-24 Time**: the crossing time is interpolated between the last detection at or before the line (d1 of 0 or less, time t1) and the first detection after it (d2 above 0, time t2), where the distance is zero: t = t1 + (t2 - t1) x (-d1) / (d2 - d1).
- **CR-25 Gap**: if a tag hasn't been seen for more than 1.5 s (raised from 0.5 s after the iPhone test, where small tags went unread for up to 1 s mid-pass), its side is reset to UNKNOWN; the next detection sets the side without reporting a crossing.
- **CR-26 Reverse**: POSITIVE to NEGATIVE changes the side without reporting.
- **CR-27 Duplicates in a frame**: if the same tag ID is found twice in one frame, the detection closest to the tag's last position is used (or the first, if there is none).
- **CR-28 Unknown tags**: crossings are reported for any valid tag ID; the Session Service records tags that don't belong to a car (Unit 2).
- **CR-29 Frames in pass**: the detector counts frames the tag was seen in since it was last on the NEGATIVE side; the count at the crossing is shown in setup (tuning aid).

## Source Switching

- **CR-30 One active source**: Simulation or Camera. Switching is not allowed while a session is running.
- **CR-31 Camera selectable**: Camera can only be selected once it is open and running.
- **CR-32 Preview without session**: the camera can run for setup and preview while Simulation is the active source; it reports crossings only when it is the active source.
