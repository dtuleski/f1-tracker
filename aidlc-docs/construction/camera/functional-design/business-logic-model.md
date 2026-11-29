# Business Logic Model: Unit 3 Camera and Tags

## 1. Pipeline

```
Camera Capture (thread) --frame, time--> Tag Detector (search box) --detections-->
Line Crossing Detector --CrossingEvent--> event loop (call_soon_threadsafe) --> Session Service
                         |
                         +--> status (fps, processing time, seen tags) and preview image
```

One background thread reads a frame, detects tags and updates the line crossing detector. Crossings are handed to the server's event loop thread-safely. If processing is slower than the camera, the camera drops frames; the measured frame rate shows the real rate.

## 2. Line Crossing State Machine (per tag)

```
UNKNOWN --d <= -3--> NEGATIVE --d >= +3--> POSITIVE (report crossing)
UNKNOWN --d >= +3--> POSITIVE (no report)
POSITIVE --d <= -3--> NEGATIVE (no report)
any --not seen for 1.5 s--> UNKNOWN
-3 < d < +3: side unchanged
```

Crossing time is interpolated between the last detection at or before the line (distance 0 or less) and the first detection after it (CR-24), so precision is better than one frame for steady speeds.

## 3. Worked Example

Line from (0, 400) to (1280, 400), direction +1 (cars drive down the image). 100 fps. A tag moves down at 2 px per ms.

| Frame time | y | Distance | Side |
|---|---|---|---|
| 10.000 | 380 | -20 | NEGATIVE |
| 10.010 | 400 | 0 | NEGATIVE (inside band) |
| 10.020 | 420 | +20 | POSITIVE: crossing |

Interpolation uses the last detection at or before the line (10.010, 0) and the first detection after it (10.020, +20): t = 10.010 + 0.010 x 0 / 20 = 10.010. Had the 10.010 frame been missed, (10.000, -20) and (10.020, +20) give the same 10.010.

## 4. Camera Lifecycle

```
closed --open--> opening --first frame--> running
running --reads fail 1 s--> disconnected --reopen every 2 s--> running
any --close--> closed
opening --cannot open--> error (message: "No camera found at device 0")
```

## 5. Tag Sheet Layout
- Page A4 or Letter, cards in a grid with 10 mm gaps.
- Each card: white square of size + 2 cells, the 7x7 tag (black border plus 5x5 data cells) drawn from the tag25h9 bit pattern as millimetre rectangles, a 0.2 mm grey cut line.
- Label under the card: "#4 NOR, tag 0".

## 6. Testable Properties

Property-based testing partial mode: PBT-02, PBT-03, PBT-07, PBT-08, PBT-09 enforced.

| ID | Component | Category | Property |
|---|---|---|---|
| TP-C1 | Line Crossing Detector | Invariant (PBT-03) | A straight pass across the line in race direction, at any angle within 60 degrees of the line's normal, any speed and any frame rate from 30 to 120 fps, with the tag seen at least once on each side beyond the band, gives exactly one crossing, timed between the two frames around the line |
| TP-C2 | Line Crossing Detector | Invariant (PBT-03) | A pass that stays on one side, goes the other way, or passes outside the segment extent gives no crossing |
| TP-C3 | Line Crossing Detector | Invariant (PBT-03) | Any path gives at most as many crossings as it has NEGATIVE-to-POSITIVE side changes beyond the band; jitter inside the band gives none |
| TP-C4 | Geometry | Invariant (PBT-03) | Flipping direction flips the sign of every distance; swapping A and B with flipped direction gives the same distances |
| TP-C5 | Tag Detector | Round-trip (PBT-02) | For any valid tag ID and size from 30 to 80 px, rendering the tag into a frame and detecting it returns that ID |
| TP-C6 | Camera settings | Round-trip (PBT-02) | Saving and loading camera settings returns the same values |

Generators (PBT-07): line segments inside a 1280x800 frame, pass angles, speeds in px/s, frame rates, jitter amplitude, tag IDs 0 to 34, tag sizes.
