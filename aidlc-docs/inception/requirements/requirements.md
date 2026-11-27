# Requirements: RC F1 Race Tracker

## Intent Analysis

- **User request**: A computer vision lap timer for 1:41 scale RC F1 races (father and son) that runs on a MacBook Air M1 with one USB global shutter camera and shows F1-style timing on the MacBook screen.
- **Request type**: New project (greenfield)
- **Scope estimate**: Multiple components: camera and tag detection, timing and race logic, browser UI, result files
- **Complexity estimate**: Moderate. The race logic is clear; the main risk is detecting small tags on fast 1:41 cars.
- **Requirements depth**: Standard

## Decisions Taken (from question files)

| Topic | Decision |
|---|---|
| Car identification | AprilTag on a small card mounted on top of each car, linked to the car in setup (Q1 A, Q15 C) |
| Camera | Arducam OV9281 USB global shutter, 100 fps model (monochrome, 1280x800, MJPG at 100 fps, about 70 degree horizontal view, M12 lens), not yet bought; plugged directly into the MacBook, mounted overhead looking down at the line (Q2 A) |
| Track width at line | 30–60 cm (Q14 B) |
| Start light | On screen only (Q3 A) |
| Grid position | Cars line up just behind the line; clock starts at lights out; the first crossing after lights out is the start, not a lap; lap 1 ends at the next crossing (Q4 A, corrected by Unit 1 Functional Design Clarification Question 1 A) |
| Jump start | Warning plus a time penalty set in setup (CQ4 B) |
| Race end | F1 style: chequered flag when the leader finishes; others finish at their next crossing; winner shown (Q5 A) |
| Sectors | None, lap times only (Q6 A) |
| Max cars | 4 (Q7 A) |
| Sessions | Race, plus optional qualifying (Q8 B, CQ3 A) |
| Qualifying format | One timed session; fastest lap ranks; laps in progress at zero may finish (CQ1 A, CQ2 A) |
| Manual correction | Add or remove a lap per car during the race (Q9 A) |
| Saving | Each session's results saved to a file on the MacBook (Q10 B) |
| Leaderboard extras | Purple and green lap colors, Final Lap banner, fastest lap highlight, chequered flag; no sounds (Q11 B) |
| Simulation mode | Yes (Q12 A) |
| App form | Small local program on the MacBook serving a full-screen browser page (Q13 A) |
| Extensions | Security: off. Resiliency: off. Property-based testing: partial (Q-Ext) |

## Functional Requirements

### FR-1 Car and Driver Setup
- The user can register up to 4 cars. Each car has: race number, driver name, 3-letter driver code (for example NOR, PIA), team, team color, and AprilTag ID.
- The car list is kept between sessions so the user does not re-enter it every race.
- Initial cars: McLaren #4 and McLaren #81. Red Bull cars are added later through the same screen.

### FR-2 Session Setup
- Before a race the user sets: number of laps, which registered cars take part, grid order, and the jump start penalty in seconds.
- Grid order comes from the latest qualifying result when one exists, and the user can change it by hand.
- Before qualifying the user sets the session length in minutes and which cars take part.

### FR-3 Car Identification
- Each car carries one AprilTag on a small card on top. The software reads the tag ID and maps it to the car.
- The app produces a printable tag sheet at the right physical size for the cards, labelled with the car number.
- The tag family and printed size are chosen during design and confirmed by a real camera test (see Risks).
- Two or more cars crossing side by side are each identified and timed separately.

### FR-4 Camera Setup and Line Calibration
- A camera setup screen shows the live camera image, the tags it detects, and the measured frame rate.
- The user places and adjusts the start/finish line on the camera image. The setting is saved.
- The user can check that each registered car's tag is detected before starting a session.

### FR-5 Line Crossing Detection
- A crossing is recorded when a car's tag moves across the start/finish line in the race direction.
- The crossing time comes from the camera frame timestamp, not from when the UI receives it.
- A minimum lap time (set in setup, with a sensible default) prevents one pass from counting twice.

### FR-6 Start Sequence
- The race screen shows an F1 start light: five red lights come on one per second, then all go out after a random hold between 0.2 and 3 seconds.
- Lights out starts the race clock and lap 1 for every car.
- The user starts the sequence with one button or key.

### FR-7 Jump Start
- If a car's tag crosses the line after the sequence starts and before lights out, that car is flagged "Jump start".
- The configured time penalty is added to that car's race time and shown next to it on the leaderboard.
- The final classification includes the penalty.
- A jump start crossing does not count as a lap.

### FR-8 Lap Counting and Timing
- Cars start just behind the line. A car's first crossing after lights out is its start crossing and does not count as a lap. A car that jump-started has already crossed, so it has no start crossing after lights out.
- Every later crossing completes a lap for that car.
- Lap 1 time runs from lights out to the end of lap 1, as in F1. Later lap times run from crossing to crossing.
- The app keeps, per car: laps completed, every lap time, last lap, best lap, and total race time.

### FR-9 Positions and Gaps
- Position order: more laps completed first; with equal laps, the car that crossed the line earlier is ahead.
- Gap to leader and interval to the car ahead are shown in seconds, measured at the line.
- A car one or more laps behind shows "+1 LAP", "+2 LAPS", and so on.

### FR-10 Leaderboard (Timing Tower)
- Columns: position, team color, car number, driver code, laps, last lap, best lap, gap to leader, interval.
- The overall fastest lap of the session is purple. A car's lap that is its personal best is green.
- The fastest lap holder is highlighted.
- A header shows session status: start lights, "LAP X/N", race clock.
- Times display to thousandths of a second, F1 style.

### FR-11 Final Lap and Finish
- When the leader starts the last lap, the screen shows a "FINAL LAP" banner.
- When the leader completes the set number of laps, the chequered flag shows and the leader is the winner.
- Every other car finishes at its next crossing after the chequered flag.
- The user can mark a car as DNF (did not finish) or end the race at any time.
- When all cars have finished or are marked DNF, the app shows a results screen with the winner, the final classification including penalties, and the fastest lap.

### FR-12 Manual Lap Correction
- During a session the user can add a lap to a car (recorded at the current time) or remove the car's most recent lap, using a key or an on-screen button per car.
- Positions, gaps and lap colors update right after a correction.

### FR-13 Qualifying
- Qualifying is optional before a race.
- A countdown shows the time left. A car's first crossing starts its first timed lap; each later crossing completes a lap.
- Cars are ranked by fastest lap. Cars without a lap time go to the back in setup order.
- When the countdown reaches zero, a car already on a lap may finish it and that lap counts. The session ends when every car has crossed the line after zero, or when the user ends it.
- The qualifying order becomes the default race grid.

### FR-14 Saving Results
- When a qualifying session or race ends, the app saves its results to a file in a local folder on the MacBook.
- The file holds: date and time, session type, settings, cars and drivers, every lap time per car, penalties, DNFs, and final classification.

### FR-15 Simulation Mode
- The app can run without a camera.
- Keyboard mode: a key per car records a crossing.
- Auto mode: simulated cars lap at different, slightly varied paces.
- Every screen and rule (start lights, jump start, qualifying, finish, corrections, saving) works the same in simulation mode.

### FR-16 Running the App
- The user starts the app with a single command on the MacBook. It opens the UI in the browser, which can go full screen.
- No internet connection is needed.

## Non-Functional Requirements

- **Platform**: macOS on the MacBook Air M1. Camera connected directly by USB.
- **Timing precision**: limited by the camera frame rate. At 100 fps a crossing is timed within about ±5 ms; at 60 fps within about ±8 ms. Times show thousandths for the F1 look, but the last digit is not exact.
- **UI update speed**: the leaderboard updates within about 0.2 seconds of a crossing.
- **Detection reliability**: the goal is to detect every crossing at race speed. This must be checked with the real camera and cars. Manual correction (FR-12) is the fallback.
- **Simplicity**: one program, one start command, no accounts, no cloud services.
- **Local only**: the web server listens only on the MacBook itself.
- **Maintainability**: race and timing logic is kept separate from camera code and UI, so it can be tested on its own and reused in simulation mode.
- **Testing**: example-based tests for the key race scenarios, plus property-based tests (partial mode) for the timing and ranking logic and for saving and loading result files.

## Assumptions

- Racing happens indoors or in steady light that is bright enough for short exposures with a global shutter camera.
- The camera can be mounted low enough over a 30–60 cm wide track that a tag card of about 1.5–2 cm is large enough in the image. Estimate: with a 70 degree horizontal view, the camera sees about 60 cm across from about 43 cm above the track (about 29 cm high for a 40 cm track). At 60 cm across, the 1280-pixel image gives about 2 pixels per mm, so a 15 mm tag is about 30 pixels across.
- The camera streams MJPG (compressed) to reach 100 fps; its uncompressed mode is limited to 10 fps.
- All cars race in the same direction through the line.

## Risks to Check Early

1. **Frame rate on macOS**: the camera is rated at 100 fps (MJPG, 1280x800). It is not yet confirmed that macOS delivers the full 100 fps to the app. Fall back to a lower rate if needed. MJPG compression may soften the edges of very small tags; check during the tag test.
2. **Tag size on 1:41 cars**: tag readability at race speed needs a real test with printed cards. Tag family, card size and camera height may need tuning.
3. **Card mounting**: the card on top of the car must stay flat and not affect handling much. The user builds it (for example a small 3D-printed or cardstock mount).

## Out of Scope

- Physical LED start light
- Sector times
- Results history screen and personal best tracking across races
- Sounds
- F1 knockout qualifying (Q1/Q2/Q3)
- More than 4 cars
- Pit stops, safety car, and flags other than the chequered flag and jump start warning
- Camera gantry and power hardware (built by the user)
