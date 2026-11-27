# Components

Design decisions from application-design-plan.md:
- **Q1 A**: one full-screen timing screen with a slim control strip and keyboard shortcuts.
- **Q2 A**: settings and results live in a `data` folder inside the app folder.
- **Q3 A**: camera and simulator both produce the same crossing events; the camera runs inside the same program.

The programming language and libraries are chosen in NFR Requirements. Names here are logical.

---

## C1 Race Engine
- **Purpose**: Applies all qualifying and race rules and produces the current standings.
- **Responsibilities**:
  - Hold the state of one session (qualifying or race).
  - Accept events: start sequence began, lights out, crossing, lap correction, DNF, end session, clock tick.
  - Calculate laps, lap times, best laps, positions, gaps, intervals, purple and green laps, Final Lap, chequered flag, finished cars, jump starts and penalties, qualifying order.
  - Produce a snapshot of the session after every event, and a final classification when the session ends.
- **Interfaces**: Called only by the Session Service. Takes time as an input with every event and never reads a clock, so the same events always give the same result.
- **Has no knowledge of**: camera, simulator, web server, UI, files.

## C2 Start Sequence
- **Purpose**: Runs the F1 start light timing.
- **Responsibilities**: Turn on five lights one per second, pick a random hold of 0.2 to 3 seconds, then signal lights out. Can be aborted.
- **Interfaces**: Started by the Session Service; reports each light step and lights out back to it with timestamps.

## C3 Crossing Sources
A crossing source turns the real world (or a simulation) into "car with tag X crossed the line at time T" events. Exactly one source is active at a time.

### C3a Camera Source
- **Purpose**: Detect real crossings from the camera.
- **Parts**:
  - **Camera Capture**: opens the USB camera, reads frames with their capture timestamps, measures frame rate.
  - **Tag Detector**: finds AprilTags in each frame and returns tag ID and position.
  - **Line Crossing Detector**: follows each tag across frames and reports a crossing when it passes the start/finish line in the race direction, once per pass.
- **Also provides**: a live preview image with detected tags and the line drawn on it, for camera setup.

### C3b Simulator Source
- **Purpose**: Produce crossings without a camera.
- **Modes**: keyboard (a key per car records a crossing now) and auto (simulated cars lap at their own pace with small variation).

## C4 Clock
- **Purpose**: One shared time base for the whole app.
- **Responsibilities**: Provide the current time from a monotonic clock. Camera frame timestamps and simulator events are expressed in this same time base, so race times are consistent.

## C5 Session Service
- **Purpose**: Runs the current session from setup to saved results.
- **Responsibilities**: Create a session from setup, start the start sequence, connect the active crossing source to the Race Engine, pass corrections and controls from the UI to the engine, push each new snapshot to the UI, and save results when the session ends.

## C6 Setup Store
- **Purpose**: Keep the garage and settings between runs.
- **Holds**: registered cars (number, driver, code, team, team color, tag ID), default session settings (laps, qualifying minutes, jump start penalty, minimum lap time), camera settings (line position, race direction), latest qualifying order.
- **Storage**: files in `data/`.
- **Rules**: max 4 cars; unique race numbers and tag IDs.

## C7 Results Store
- **Purpose**: Save and read finished sessions.
- **Storage**: one file per session in `data/results/`, named by date, time and session type.
- **Contents**: date and time, session type, settings, cars, every lap time, penalties, DNFs, final classification.

## C8 Tag Sheet Generator
- **Purpose**: Produce a printable page with one AprilTag per registered car at the chosen physical size, labelled with car number and driver code.

## C9 Web Server
- **Purpose**: The single program's front door for the browser.
- **Responsibilities**: Serve the UI pages; provide actions for setup and race control; push live snapshots to the UI; stream the camera preview; serve the tag sheet. Listens only on the MacBook itself.
- **Started by**: the single start command, which also opens the browser.

## C10 Browser UI
- **Purpose**: Everything the Race Director and Driver see and touch.
- **Screens**:
  - **Home**: choose Garage, Camera Setup, Qualifying, Race, or Simulation on/off.
  - **Garage**: add, edit, delete cars; open the tag sheet.
  - **Camera Setup**: live preview, frame rate, drag the line, set direction, pre-session "tag seen" check.
  - **Qualifying Setup** and **Race Setup**: cars, laps or minutes, grid order, penalty, minimum lap time.
  - **Timing Screen** (full screen): F1 start lights, header (LAP X/N or countdown, race clock, FINAL LAP, chequered flag), timing tower, slim control strip (+1/-1 lap and DNF per car, start, end session) and keyboard shortcuts.
  - **Results**: winner, classification with penalties, DNFs, fastest lap.
- **Holds no race logic**: it only displays snapshots and sends user actions.
