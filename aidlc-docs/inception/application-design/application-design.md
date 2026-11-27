# Application Design: RC F1 Race Tracker

Consolidates components.md, component-methods.md, services.md and component-dependency.md. Detailed business rules come in Functional Design.

## Requirements Coverage

| Requirement | Components |
|---|---|
| FR-1 Car and Driver Setup | C6 Setup Store, C10 UI (Garage) |
| FR-2 Session Setup | C5 Session Service, C6 Setup Store, C10 UI (Setup screens) |
| FR-3 Car Identification | C3a Camera Source (Tag Detector), C8 Tag Sheet Generator |
| FR-4 Camera Setup and Line Calibration | C3a Camera Source, C6 Setup Store, C10 UI (Camera Setup) |
| FR-5 Line Crossing Detection | C3a Line Crossing Detector, C4 Clock, C1 Race Engine (minimum lap time) |
| FR-6 Start Sequence | C2 Start Sequence, C10 UI (lights) |
| FR-7 Jump Start | C1 Race Engine |
| FR-8 Lap Counting and Timing | C1 Race Engine |
| FR-9 Positions and Gaps | C1 Race Engine |
| FR-10 Leaderboard | C1 Race Engine (snapshot), C10 UI (Timing Screen) |
| FR-11 Final Lap and Finish | C1 Race Engine, C10 UI (banners, Results) |
| FR-12 Manual Lap Correction | C1 Race Engine, C5 Session Service, C10 UI (control strip) |
| FR-13 Qualifying | C1 Race Engine, C5 Session Service |
| FR-14 Saving Results | C7 Results Store, C5 Session Service |
| FR-15 Simulation Mode | C3b Simulator Source |
| FR-16 Running the App | C9 Web Server (single start command) |


---

## Components

Design decisions from application-design-plan.md:
- **Q1 A**: one full-screen timing screen with a slim control strip and keyboard shortcuts.
- **Q2 A**: settings and results live in a `data` folder inside the app folder.
- **Q3 A**: camera and simulator both produce the same crossing events; the camera runs inside the same program.

The programming language and libraries are chosen in NFR Requirements. Names here are logical.

---

### C1 Race Engine
- **Purpose**: Applies all qualifying and race rules and produces the current standings.
- **Responsibilities**:
  - Hold the state of one session (qualifying or race).
  - Accept events: start sequence began, lights out, crossing, lap correction, DNF, end session, clock tick.
  - Calculate laps, lap times, best laps, positions, gaps, intervals, purple and green laps, Final Lap, chequered flag, finished cars, jump starts and penalties, qualifying order.
  - Produce a snapshot of the session after every event, and a final classification when the session ends.
- **Interfaces**: Called only by the Session Service. Takes time as an input with every event and never reads a clock, so the same events always give the same result.
- **Has no knowledge of**: camera, simulator, web server, UI, files.

### C2 Start Sequence
- **Purpose**: Runs the F1 start light timing.
- **Responsibilities**: Turn on five lights one per second, pick a random hold of 0.2 to 3 seconds, then signal lights out. Can be aborted.
- **Interfaces**: Started by the Session Service; reports each light step and lights out back to it with timestamps.

### C3 Crossing Sources
A crossing source turns the real world (or a simulation) into "car with tag X crossed the line at time T" events. Exactly one source is active at a time.

#### C3a Camera Source
- **Purpose**: Detect real crossings from the camera.
- **Parts**:
  - **Camera Capture**: opens the USB camera, reads frames with their capture timestamps, measures frame rate.
  - **Tag Detector**: finds AprilTags in each frame and returns tag ID and position.
  - **Line Crossing Detector**: follows each tag across frames and reports a crossing when it passes the start/finish line in the race direction, once per pass.
- **Also provides**: a live preview image with detected tags and the line drawn on it, for camera setup.

#### C3b Simulator Source
- **Purpose**: Produce crossings without a camera.
- **Modes**: keyboard (a key per car records a crossing now) and auto (simulated cars lap at their own pace with small variation).

### C4 Clock
- **Purpose**: One shared time base for the whole app.
- **Responsibilities**: Provide the current time from a monotonic clock. Camera frame timestamps and simulator events are expressed in this same time base, so race times are consistent.

### C5 Session Service
- **Purpose**: Runs the current session from setup to saved results.
- **Responsibilities**: Create a session from setup, start the start sequence, connect the active crossing source to the Race Engine, pass corrections and controls from the UI to the engine, push each new snapshot to the UI, and save results when the session ends.

### C6 Setup Store
- **Purpose**: Keep the garage and settings between runs.
- **Holds**: registered cars (number, driver, code, team, team color, tag ID), default session settings (laps, qualifying minutes, jump start penalty, minimum lap time), camera settings (line position, race direction), latest qualifying order.
- **Storage**: files in `data/`.
- **Rules**: max 4 cars; unique race numbers and tag IDs.

### C7 Results Store
- **Purpose**: Save and read finished sessions.
- **Storage**: one file per session in `data/results/`, named by date, time and session type.
- **Contents**: date and time, session type, settings, cars, every lap time, penalties, DNFs, final classification.

### C8 Tag Sheet Generator
- **Purpose**: Produce a printable page with one AprilTag per registered car at the chosen physical size, labelled with car number and driver code.

### C9 Web Server
- **Purpose**: The single program's front door for the browser.
- **Responsibilities**: Serve the UI pages; provide actions for setup and race control; push live snapshots to the UI; stream the camera preview; serve the tag sheet. Listens only on the MacBook itself.
- **Started by**: the single start command, which also opens the browser.

### C10 Browser UI
- **Purpose**: Everything the Race Director and Driver see and touch.
- **Screens**:
  - **Home**: choose Garage, Camera Setup, Qualifying, Race, or Simulation on/off.
  - **Garage**: add, edit, delete cars; open the tag sheet.
  - **Camera Setup**: live preview, frame rate, drag the line, set direction, pre-session "tag seen" check.
  - **Qualifying Setup** and **Race Setup**: cars, laps or minutes, grid order, penalty, minimum lap time.
  - **Timing Screen** (full screen): F1 start lights, header (LAP X/N or countdown, race clock, FINAL LAP, chequered flag), timing tower, slim control strip (+1/-1 lap and DNF per car, start, end session) and keyboard shortcuts.
  - **Results**: winner, classification with penalties, DNFs, fastest lap.
- **Holds no race logic**: it only displays snapshots and sends user actions.


---

## Component Methods

Signatures are written in neutral pseudo-code; exact types follow the language chosen in NFR Requirements. Detailed rules (how positions, gaps, penalties, qualifying end, and crossing detection work) are defined in Functional Design.

Times are seconds on the shared Clock (C4) unless noted.

---

### Shared Data Types

| Type | Fields |
|---|---|
| Car | id, number, driver_name, driver_code, team, team_color, tag_id |
| RaceSettings | car_ids, grid_order, laps, jump_start_penalty_s, min_lap_time_s |
| QualifyingSettings | car_ids, duration_s, min_lap_time_s |
| CrossingEvent | tag_id, time, source ("camera" or "sim" or "manual") |
| SessionSnapshot | session_type, status, clock, lights_on (0-5), lap_display (current/total) or time_left, banners (FINAL_LAP, CHEQUERED), rows: list of StandingRow |
| StandingRow | position, car_id, laps, last_lap, best_lap, gap, interval, lap_color (purple, green, none), fastest_lap_holder, penalty_s, jump_start, finished, dnf |
| Classification | session_type, rows (position, car_id, laps, total_time, penalty_s, gap, status), fastest_lap (car_id, time), winner_car_id |
| SessionResult | started_at (wall clock), session_type, settings, cars, laps_per_car, penalties, dnfs, classification |
| CameraSettings | line_start (x, y), line_end (x, y), race_direction |
| TagDetection | tag_id, center (x, y), corners, frame_time |

---

### C1 Race Engine

| Method | Purpose |
|---|---|
| `new_race(settings: RaceSettings, cars: list<Car>) -> RaceEngine` | Create a race ready for the start sequence |
| `new_qualifying(settings: QualifyingSettings, cars: list<Car>) -> RaceEngine` | Create a qualifying session ready to start |
| `start_sequence_began(time)` | Race: from now until lights out, crossings are jump starts |
| `lights_out(time)` | Race: clock starts, lap 1 begins for every car |
| `start_qualifying(time)` | Qualifying: countdown starts |
| `crossing(car_id, time)` | Record a line crossing for a car |
| `add_lap(car_id, time)` | Manual: add a lap at the given time |
| `remove_last_lap(car_id)` | Manual: remove the car's most recent lap |
| `mark_dnf(car_id)` | Retire a car |
| `tick(time)` | Advance time (qualifying countdown reaching zero, clock display) |
| `end_session(time)` | End the session now |
| `snapshot(time) -> SessionSnapshot` | Current standings and status |
| `is_finished() -> bool` | True when the session has ended |
| `classification() -> Classification` | Final order, penalties applied |
| `to_result(started_at) -> SessionResult` | Everything needed for the results file |

### C2 Start Sequence

| Method | Purpose |
|---|---|
| `start(on_light(count, time), on_lights_out(time))` | Run five lights one per second, random hold 0.2-3 s, then lights out |
| `abort()` | Stop the sequence before lights out |

### C3 Crossing Sources (common interface)

| Method | Purpose |
|---|---|
| `start(on_crossing(CrossingEvent))` | Begin producing crossing events |
| `stop()` | Stop producing events |
| `status() -> SourceStatus` | Running or not, plus source details (frame rate, camera found) |

#### C3a Camera Source extras

| Method | Purpose |
|---|---|
| `CameraCapture.open(device) -> bool` | Open the USB camera |
| `CameraCapture.read() -> (frame, frame_time)` | Next frame with its capture time on the shared Clock |
| `CameraCapture.measured_fps() -> number` | Actual frame rate |
| `TagDetector.detect(frame, frame_time) -> list<TagDetection>` | Find tags in one frame |
| `LineCrossingDetector.update(detections: list<TagDetection>) -> list<CrossingEvent>` | Follow tags and report crossings in race direction |
| `LineCrossingDetector.configure(settings: CameraSettings)` | Set line and direction |
| `CameraSource.preview_frame() -> image` | Latest frame with tags and line drawn |
| `CameraSource.seen_tags(since) -> set<tag_id>` | Tags seen recently, for the pre-session check |

#### C3b Simulator Source extras

| Method | Purpose |
|---|---|
| `SimulatorSource.set_mode("keyboard" or "auto")` | Choose mode |
| `SimulatorSource.key_crossing(car_slot)` | Keyboard mode: record a crossing now |
| `SimulatorSource.configure_auto(car_paces)` | Auto mode: base lap time per car |

### C4 Clock

| Method | Purpose |
|---|---|
| `now() -> time` | Current monotonic time |
| `wall_time() -> datetime` | Date and time for results files only |

### C5 Session Service

| Method | Purpose |
|---|---|
| `create_race(settings) -> SessionSnapshot` | Validate settings and prepare a race |
| `create_qualifying(settings) -> SessionSnapshot` | Validate settings and prepare qualifying |
| `start()` | Race: run start sequence. Qualifying: start countdown |
| `correct(car_id, "+1" or "-1")` | Manual lap correction |
| `dnf(car_id)` | Retire a car |
| `end()` | End the session |
| `current_snapshot() -> SessionSnapshot` | For a UI that just connected |
| `subscribe(on_snapshot)` | Receive every new snapshot |
| `use_source("camera" or "sim")` | Choose the active crossing source |

### C6 Setup Store

| Method | Purpose |
|---|---|
| `list_cars() -> list<Car>` | Garage contents |
| `save_car(car) -> Car` | Add or update; enforces limit and uniqueness |
| `delete_car(car_id)` | Remove a car |
| `get_defaults() / save_defaults(...)` | Default session settings |
| `get_camera_settings() / save_camera_settings(CameraSettings)` | Line and direction |
| `get_last_qualifying_order() / save_last_qualifying_order(list<car_id>)` | Default race grid |

### C7 Results Store

| Method | Purpose |
|---|---|
| `save(result: SessionResult) -> file_path` | Write a results file |
| `load(file_path) -> SessionResult` | Read a results file back |

### C8 Tag Sheet Generator

| Method | Purpose |
|---|---|
| `render(cars: list<Car>, tag_size_mm) -> printable page` | Tags at true size with labels |

### C9 Web Server

| Endpoint (logical) | Purpose |
|---|---|
| Pages | Serve the UI screens |
| Garage actions | List, save, delete cars |
| Settings actions | Read and save defaults and camera settings |
| Session actions | Create race or qualifying, start, correct, DNF, end, choose source |
| Simulator actions | Keyboard crossing, auto mode on/off |
| Live updates channel | Push SessionSnapshot to the UI after every event |
| Camera preview stream | Live preview image for Camera Setup |
| Tag sheet | Printable page |
| Results | List saved results (file names only; no history screen) |

### C10 Browser UI
No business methods. Screens render SessionSnapshot and call Web Server actions. Keyboard shortcuts map to the same actions as the control strip.


---

## Services

The app is one program. "Services" here are the orchestration parts inside it that combine components to carry out user actions.

### S1 Session Service (C5)
- **Responsibility**: Run one qualifying session or race from setup to saved results.
- **Uses**: Race Engine (C1), Start Sequence (C2), active Crossing Source (C3), Clock (C4), Setup Store (C6), Results Store (C7).
- **Orchestration, race**:
  1. UI sends Race Setup; service validates it against the Setup Store and creates a Race Engine.
  2. UI sends Start; service tells the engine the start sequence began and starts the Start Sequence.
  3. Each light step is pushed to the UI. At lights out, the service calls `lights_out(time)` on the engine.
  4. Every crossing event from the source is mapped from tag ID to car and passed to the engine with its timestamp.
  5. Corrections, DNF and End from the UI go to the engine.
  6. After every engine call the service pushes a new snapshot to the UI.
  7. When the engine reports finished, the service saves the result with the Results Store and pushes the classification.
- **Orchestration, qualifying**: same, without the Start Sequence. Start begins the countdown; a periodic tick lets the engine detect time zero. On finish, the qualifying order is saved as the default race grid.
- **Only one session at a time.** Creating a new session while one is running requires ending the current one.

### S2 Setup Service (C6 behind Web Server actions)
- **Responsibility**: Garage and settings management.
- **Uses**: Setup Store (C6), Tag Sheet Generator (C8).
- **Rules enforced**: max 4 cars, unique numbers and tag IDs, valid defaults.

### S3 Camera Service (C3a)
- **Responsibility**: Own the camera's lifecycle and the setup preview.
- **Uses**: Camera Capture, Tag Detector, Line Crossing Detector, Setup Store (camera settings), Clock.
- **Orchestration**: opens the camera when Camera Setup or a camera session needs it; applies the saved line and direction; serves the preview and "tags seen" list; when selected as the active source, sends crossing events to the Session Service.
- **Failure**: if no camera is found, reports it to the UI, which offers simulation mode.

### S4 Simulator Service (C3b)
- **Responsibility**: Provide crossings in keyboard or auto mode, using the Clock for timestamps.
- **Orchestration**: when simulation is the active source, keyboard actions from the UI and auto-mode laps become crossing events for the Session Service.

### S5 Live Update Broadcast (inside C9)
- **Responsibility**: Push every new snapshot to every open UI page, and send the current snapshot to a page that connects mid-session (for example after a browser refresh).


---

## Component Dependencies

### Dependency Matrix

Rows depend on columns ("X" means the row uses the column).

| Component | C1 Engine | C2 Start Seq | C3a Camera | C3b Sim | C4 Clock | C5 Session | C6 Setup | C7 Results | C8 Tag Sheet | C9 Server |
|---|---|---|---|---|---|---|---|---|---|---|
| C1 Race Engine | | | | | | | | | | |
| C2 Start Sequence | | | | | X | | | | | |
| C3a Camera Source | | | | | X | | X | | | |
| C3b Simulator Source | | | | | X | | | | | |
| C4 Clock | | | | | | | | | | |
| C5 Session Service | X | X | X | X | X | | X | X | | |
| C6 Setup Store | | | | | | | | | | |
| C7 Results Store | | | | | | | | | | |
| C8 Tag Sheet | | | | | | | | | | |
| C9 Web Server | | | X | X | | X | X | X | X | |
| C10 Browser UI | | | | | | | | | | X |

Key points:
- **The Race Engine depends on nothing.** It can be tested on its own and driven by the simulator, the camera or tests in the same way.
- **The Browser UI talks only to the Web Server.**
- **Camera and Simulator are interchangeable** behind the Crossing Source interface.

### Communication Patterns

| From | To | Pattern |
|---|---|---|
| Browser UI | Web Server | Request/response for setup and control actions |
| Web Server | Browser UI | Push channel for live snapshots; image stream for camera preview |
| Crossing Source | Session Service | Event callback: CrossingEvent(tag_id, time, source) |
| Start Sequence | Session Service | Event callbacks: light step, lights out |
| Session Service | Race Engine | Direct method calls with explicit times |
| Session Service | Results Store, Setup Store | Direct calls; files in `data/` |

### Data Flow: a Lap During a Race

```mermaid
flowchart LR
    CAM["Camera Capture"] --> DET["Tag Detector"]
    DET --> LCD["Line Crossing Detector"]
    SIM["Simulator Source"] --> SES["Session Service"]
    LCD --> SES
    SES --> ENG["Race Engine"]
    ENG --> SES
    SES --> SRV["Web Server"]
    SRV --> UI["Browser UI"]
    UI --> SRV
    SES --> RES["Results Store"]
```

#### Text Alternative
```
Camera Capture -> Tag Detector -> Line Crossing Detector --+
                                                           |
Simulator Source ------------------------------------------+--> Session Service
                                                                  |      ^
                                                                  v      |
                                                              Race Engine
Session Service -> Web Server -> Browser UI (snapshot pushed)
Browser UI -> Web Server -> Session Service (start, +1/-1 lap, DNF, end)
Session Service -> Results Store (when the session ends)
```

### Data Flow: Race Start
```
1. UI "Start" -> Web Server -> Session Service
2. Session Service -> Race Engine.start_sequence_began(t0)
3. Session Service -> Start Sequence.start()
4. Start Sequence -> light 1..5 (one per second) -> Session Service -> snapshot to UI
5. Start Sequence -> lights out (t1) -> Session Service -> Race Engine.lights_out(t1)
6. Crossings between t0 and t1 -> Race Engine flags jump start
```
