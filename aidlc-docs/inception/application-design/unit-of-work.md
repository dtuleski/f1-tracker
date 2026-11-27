# Units of Work

The app is one program (a monolith) built in three units, in order. Decisions: unit-of-work-plan.md Q1 A and Q2 A.

---

## Unit 1: Race Engine (`race_engine`)
- **Goal**: All race and qualifying rules, fully tested, with no camera, server or UI.
- **Components**: C1 Race Engine, C2 Start Sequence (timing logic only), C4 Clock, C7 Results Store, plus the shared data types (Car, settings, CrossingEvent, SessionSnapshot, Classification, SessionResult).
- **Responsibilities**:
  - Lap counting and lap times from lights out
  - Positions, gaps, intervals, "+N LAPS"
  - Purple and green laps, fastest lap holder
  - Jump start detection and time penalties
  - Final Lap, chequered flag, finishing at next crossing, DNF, end session
  - Minimum lap time filter
  - Manual +1 and -1 lap
  - Qualifying: countdown, first crossing starts timed lap, lap in progress at zero, ranking and tie-break, cars without time
  - Final classification with penalties
  - Writing and reading results files
- **Done when**: the race-logic acceptance criteria in US-7 and US-10 to US-16 pass as automated tests (example-based and property-based), driven by scripted events.
- **Construction stages**: Functional Design, NFR Requirements (tech stack for the whole app), Code Generation.

## Unit 2: App, UI and Simulation (`app`)
- **Goal**: The complete race-day app running in simulation mode.
- **Components**: C5 Session Service, C6 Setup Store, C3b Simulator Source, C9 Web Server, C10 Browser UI (all screens except Camera Setup and tag sheet).
- **Responsibilities**:
  - One start command that opens the browser
  - Garage: add, edit, delete cars with the 4-car limit and unique numbers and tag IDs
  - Qualifying Setup and Race Setup screens
  - Timing Screen: start lights, header, timing tower, FINAL LAP, chequered flag, control strip, keyboard shortcuts
  - Results screen
  - Live updates, including after a browser refresh
  - Simulator in keyboard and auto modes
  - Saving results through Unit 1 when a session ends
  - Listening only on the MacBook
- **Done when**: a full qualifying session and race can be run with the simulator and every UI acceptance criterion in US-1, US-5 to US-9 and US-12 to US-17 is met.
- **Construction stages**: Code Generation. Functional Design is skipped because the rules live in Unit 1; the screens follow the stories and the application design.

## Unit 3: Camera and Tags (`camera`)
- **Goal**: Real crossings from the overhead camera.
- **Components**: C3a Camera Source (Camera Capture, Tag Detector, Line Crossing Detector), C8 Tag Sheet Generator, Camera Setup screen and tag sheet page in the UI.
- **Responsibilities**:
  - Open the Arducam OV9281 at the highest frame rate macOS delivers, and measure it
  - Frame timestamps on the shared Clock
  - AprilTag detection, including cars side by side
  - Line crossing in race direction, once per pass
  - Live preview with tags and line drawn
  - Line placement and direction saved
  - "Tag seen" pre-session check
  - "No camera found" message offering simulation mode
  - Printable tag sheet at true size
- **Done when**: US-2, US-3, US-4 and the camera part of US-11 pass. Line-crossing logic is tested with recorded or synthetic tag positions; a checklist covers the first real test at the track.
- **Construction stages**: Functional Design (line crossing and repeat-detection rules), Code Generation.

---

## Code Organization (greenfield, monolith with modules)

```
f1-tracker/
  src/
    race_engine/      Unit 1: rules, start sequence timing, clock, results files
    app/              Unit 2: session service, setup store, simulator, web server, UI files
    camera/           Unit 3: capture, tag detection, line crossing, tag sheet
  tests/
    race_engine/      example-based and property-based tests
    app/
    camera/
  data/               created at first run: cars, settings, camera line
    results/          one file per finished session
  README.md           how to install, start, and run tests
  (start command)     single entry point at the root
```

Rules:
- `race_engine` imports nothing from `app` or `camera`.
- `camera` imports only shared types and the Clock from `race_engine`; the app registers it as a crossing source.
- `app` imports from both and wires them together.
- `data/` holds user data and is not part of the code.
- Exact file names, the start command, and the dependency manifest follow the tech stack chosen in NFR Requirements.
