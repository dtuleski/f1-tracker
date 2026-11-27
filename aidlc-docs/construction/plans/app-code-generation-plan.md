# Code Generation Plan: Unit 2 App, UI and Simulation

This plan is the single source of truth for Unit 2 code generation. Steps are done in order and ticked when finished.

## Unit Context
- **Workspace root**: /Users/diego.tuleski/dev/f1-tracker
- **Code location**: `src/app/` (Python and the web page in `src/app/static/`), tests in `tests/app/`
- **Stories (primary)**: US-1, US-5, US-6, US-8, US-9, US-17
- **Stories (display and control parts)**: US-7, US-10, US-12, US-13, US-14, US-15, US-16
- **Depends on**: Unit 1 (`race_engine`): RaceEngine, plan_start, Clock, ResultsStore, SessionLog, recover, formatting
- **Used by**: Unit 3 plugs a camera crossing source into the Session Service and adds the Camera Setup screen and tag sheet
- **Data owned**: `data/cars.json`, `data/settings.json` (defaults, camera settings, last qualifying order)
- **Design inputs**: application design (components C3b, C5, C6, C9, C10; services S1, S2, S4, S5), unit-of-work.md, nfr-requirements.md (NFR-U1 to U5, NFR-R1, R2, R4, R5, NFR-S1), tech-stack-decisions.md
- **Functional Design**: skipped for this unit (rules live in Unit 1)

## Decisions Made in This Plan (review these)
- **Address**: the app runs at `http://127.0.0.1:8000`; if port 8000 is busy it tries 8001 to 8010.
- **One page**: a single web page with screens switched in place: Home, Garage, Qualifying Setup, Race Setup, Timing, Results.
- **Keyboard shortcuts on the Timing screen**:
  - `Space`: start (lights for a race, countdown for qualifying)
  - `Esc`: abort the start lights
  - `Shift` + `1` to `4`: +1 lap for the car in that slot
  - `Alt` + `1` to `4`: -1 lap for that car
  - `1` to `4` (simulation keyboard mode only): that car crosses the line now
  - DNF and End are on-screen buttons with a confirm step, so they can't be pressed by accident
  - "Slot" means the car's place in the session's car list, shown on the control strip as "1 NOR", "2 PIA"
- **Simulation auto mode**: each car gets a base lap time between 10 and 15 s (from your track) plus or minus up to 0.4 s per lap. Auto cars never jump the start.
- **Live updates**: the server pushes a snapshot after every event and 10 times per second while a session runs, so the clock and countdown move smoothly.
- **Car details in setup**: number, driver name, 3-letter code, team, team color and tag ID. Team color has presets for McLaren, Red Bull, Ferrari, Mercedes and others, plus a custom color.
- **Recovery**: if an interrupted session is found at start, the Home screen shows a "Recover interrupted session" button (NFR-R2).
- **Shared type added to Unit 1**: `CrossingEvent(tag_id, time, origin)` goes into `race_engine/models.py`, so the camera unit depends only on Unit 1 types.
- **Start sequence timer**: runs in the server's event loop and calls the engine at each light and at lights out; the sleep function and clock can be swapped in tests.
- **Frontend tests**: no JavaScript test framework (keeps the setup simple). The page is checked through API and WebSocket tests, a test that every control has a stable `data-testid`, and a manual checklist in Build and Test.

## Steps

### Step 1: Project setup
- [x] `requirements.txt` (runtime): fastapi 0.165.0, uvicorn 0.54.0, websockets 17.4
- [x] `requirements-dev.txt`: includes `requirements.txt`, adds httpx2 2.16.2 (API test client; replaces httpx, which Starlette now warns about)
- [x] `run.sh`: creates `.venv` if missing, installs runtime requirements when they change, starts the app (`python -m app`) and opens the browser
- [x] `test.sh`: unchanged command, installs updated dev requirements
- [x] Package folders `src/app/`, `src/app/static/`, `tests/app/`

### Step 2: Shared crossing event type
- [x] Add `CrossingEvent` to `src/race_engine/models.py` and export it

### Step 3: Config and Setup Store (C6, US-1)
- [x] `src/app/config.py`: data folder, host 127.0.0.1, port range
- [x] `src/app/setup_store.py`: cars (list, save, delete) with max 4 cars, unique numbers and tag IDs, 3-letter code, valid color; defaults (laps, qualifying minutes, penalty, minimum lap time); camera settings; last qualifying order; saved as JSON in `data/` with safe writes

### Step 4: Crossing sources and simulator (C3b, US-5)
- [x] `src/app/crossing_source.py`: crossing source interface (`start`, `stop`, `status`, session start/end hooks)
- [x] `src/app/simulator.py`: keyboard mode (slot to crossing at clock time) and auto mode (asyncio task per car, paces 10 to 15 s with variation)

### Step 5: Session Service (C5, S1, S5)
- [x] `src/app/session_service.py`:
  - create race or qualifying from setup (validated by Unit 1; errors returned as readable messages, NFR-R4)
  - start: race start sequence timer (plan_start, light steps, lights out) or qualifying countdown; abort
  - map crossing events from tag ID to car; pass to engine
  - +1/-1 lap, DNF, end
  - session log written for every event before the snapshot is pushed (NFR-R1)
  - when the session finishes: save results, close log; after qualifying, save the order as default grid (BR-100)
  - subscribers get every new snapshot; 10 Hz ticks while running
  - recovery of interrupted sessions (NFR-R2)
  - only one session at a time
- [x] `src/app/snapshot_view.py`: turns a snapshot and the cars into JSON for the page, with formatted times and gaps, team colors, driver codes, banners and lights

### Step 6: Web server (C9)
- [x] `src/app/server.py`: FastAPI app bound to 127.0.0.1 (NFR-S1):
  - page and static files
  - cars: list, add, update, delete
  - defaults: read, save
  - session: current state, create race, create qualifying, start, abort, correct (+1/-1), DNF, end, close results
  - simulation: on/off, mode, keyboard crossing
  - results: list saved files
  - recovery: list, recover
  - WebSocket `/ws`: current snapshot on connect, then every update (NFR-R5)
- [x] `src/app/__main__.py`: pick a free port, start the server, open the browser (US-17)

### Step 7: Browser UI (C10)
- [x] `src/app/static/index.html`: screens and controls, every interactive element with a `data-testid` named `{screen}-{element-role}`
- [x] `src/app/static/app.css`: dark F1 look; tower text sized for 2-4 m (NFR-U1); full-width start lights, FINAL LAP and chequered flag (NFR-U2); purple/green/team colors (NFR-U3)
- [x] `src/app/static/app.js`: screen switching, forms, WebSocket client with reconnect, timing tower rendering, start lights, banners, control strip, keyboard shortcuts (NFR-U4), results screen

### Step 8: Tests
- [x] `tests/app/test_setup_store_examples.py`: US-1 criteria (add, limit of 4, duplicates refused, edit, delete, kept after restart)
- [x] `tests/app/test_setup_store_properties.py`: cars and settings JSON round-trip (PBT-02) with shared generators from Unit 1
- [x] `tests/app/test_simulator_examples.py`: keyboard crossing time, auto pace range (US-5)
- [x] `tests/app/test_session_service_examples.py`: with a fake clock and fake sleep: full race in simulation (lights, jump start, laps, Final Lap, chequered flag, results saved), qualifying sets the default grid, corrections, DNF, abort, cancel, session log and recovery, invalid setup messages (US-5 to US-9, US-13 to US-16)
- [x] `tests/app/test_snapshot_view_examples.py`: formatted rows, banners, lights
- [x] `tests/app/test_server_examples.py`: API and WebSocket (state on connect, update after crossing, refresh), errors as readable messages, page served with all `data-testid`s (US-17, NFR-R4, NFR-R5)

### Step 9: Documentation
- [x] `README.md`: start with `./run.sh`, screens, keyboard shortcuts, simulation mode, recovery
- [x] `aidlc-docs/construction/app/code/code-summary.md`

### Step 10: Run and check
- [x] Run `./test.sh` and fix failures
- [x] Start the app with `./run.sh` and check the page and API answer on 127.0.0.1

## Story Traceability Checklist
- [x] US-1 Register cars and drivers
- [x] US-5 Use simulation mode
- [x] US-6 Set up qualifying
- [x] US-8 Set up the race
- [x] US-9 Start with F1 lights
- [x] US-17 Start the app with one command
- [x] Display and control parts of US-7, US-10, US-12, US-13, US-14, US-15, US-16

## Scope
10 steps, about 10 Python files, 3 web files and 6 test files.
