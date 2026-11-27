# Component Methods

Signatures are written in neutral pseudo-code; exact types follow the language chosen in NFR Requirements. Detailed rules (how positions, gaps, penalties, qualifying end, and crossing detection work) are defined in Functional Design.

Times are seconds on the shared Clock (C4) unless noted.

---

## Shared Data Types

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

## C1 Race Engine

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

## C2 Start Sequence

| Method | Purpose |
|---|---|
| `start(on_light(count, time), on_lights_out(time))` | Run five lights one per second, random hold 0.2-3 s, then lights out |
| `abort()` | Stop the sequence before lights out |

## C3 Crossing Sources (common interface)

| Method | Purpose |
|---|---|
| `start(on_crossing(CrossingEvent))` | Begin producing crossing events |
| `stop()` | Stop producing events |
| `status() -> SourceStatus` | Running or not, plus source details (frame rate, camera found) |

### C3a Camera Source extras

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

### C3b Simulator Source extras

| Method | Purpose |
|---|---|
| `SimulatorSource.set_mode("keyboard" or "auto")` | Choose mode |
| `SimulatorSource.key_crossing(car_slot)` | Keyboard mode: record a crossing now |
| `SimulatorSource.configure_auto(car_paces)` | Auto mode: base lap time per car |

## C4 Clock

| Method | Purpose |
|---|---|
| `now() -> time` | Current monotonic time |
| `wall_time() -> datetime` | Date and time for results files only |

## C5 Session Service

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

## C6 Setup Store

| Method | Purpose |
|---|---|
| `list_cars() -> list<Car>` | Garage contents |
| `save_car(car) -> Car` | Add or update; enforces limit and uniqueness |
| `delete_car(car_id)` | Remove a car |
| `get_defaults() / save_defaults(...)` | Default session settings |
| `get_camera_settings() / save_camera_settings(CameraSettings)` | Line and direction |
| `get_last_qualifying_order() / save_last_qualifying_order(list<car_id>)` | Default race grid |

## C7 Results Store

| Method | Purpose |
|---|---|
| `save(result: SessionResult) -> file_path` | Write a results file |
| `load(file_path) -> SessionResult` | Read a results file back |

## C8 Tag Sheet Generator

| Method | Purpose |
|---|---|
| `render(cars: list<Car>, tag_size_mm) -> printable page` | Tags at true size with labels |

## C9 Web Server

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

## C10 Browser UI
No business methods. Screens render SessionSnapshot and call Web Server actions. Keyboard shortcuts map to the same actions as the control strip.
