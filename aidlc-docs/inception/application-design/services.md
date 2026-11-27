# Services

The app is one program. "Services" here are the orchestration parts inside it that combine components to carry out user actions.

## S1 Session Service (C5)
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

## S2 Setup Service (C6 behind Web Server actions)
- **Responsibility**: Garage and settings management.
- **Uses**: Setup Store (C6), Tag Sheet Generator (C8).
- **Rules enforced**: max 4 cars, unique numbers and tag IDs, valid defaults.

## S3 Camera Service (C3a)
- **Responsibility**: Own the camera's lifecycle and the setup preview.
- **Uses**: Camera Capture, Tag Detector, Line Crossing Detector, Setup Store (camera settings), Clock.
- **Orchestration**: opens the camera when Camera Setup or a camera session needs it; applies the saved line and direction; serves the preview and "tags seen" list; when selected as the active source, sends crossing events to the Session Service.
- **Failure**: if no camera is found, reports it to the UI, which offers simulation mode.

## S4 Simulator Service (C3b)
- **Responsibility**: Provide crossings in keyboard or auto mode, using the Clock for timestamps.
- **Orchestration**: when simulation is the active source, keyboard actions from the UI and auto-mode laps become crossing events for the Session Service.

## S5 Live Update Broadcast (inside C9)
- **Responsibility**: Push every new snapshot to every open UI page, and send the current snapshot to a page that connects mid-session (for example after a browser refresh).
