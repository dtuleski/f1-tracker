# F1 Tracker

An F1-style lap timer for 1:41 scale RC F1 cars. It runs on a MacBook with an
overhead Arducam OV9281 USB camera. Each car wears a small AprilTag card, and
the MacBook screen shows F1 start lights, a live timing tower, Final Lap,
the chequered flag and results.

## Status

| Unit | What | Status |
|---|---|---|
| 1 Race Engine | Race and qualifying rules, start light timing, results files, crash-safe session log | Done |
| 2 App, UI and Simulation | One-command start, setup screens, timing screen, simulator | Done |
| 3 Camera and Tags | Camera capture, AprilTag detection, line crossing, tag sheet | Done (needs a real camera test) |

## Requirements

- macOS on Apple Silicon (built for a MacBook Air M1)
- Python 3.11 or newer

## Start the app

```
./run.sh
```

The first run creates `.venv/` and installs what's needed. The app then runs
at `http://127.0.0.1:8000/` (only this MacBook can reach it) and opens the
browser. Press `Ctrl+C` in the terminal to stop it. Use the **Full screen**
button on the Home screen for race day.

## Race day

1. **Garage**: add each car (number, driver, 3-letter code, team, team color, tag ID 0-34). Up to 4 cars.
2. **Qualifying** (optional): pick cars and minutes, then **Go to timing screen** and press `Space`.
3. **Race**: pick cars, laps, jump start penalty and minimum lap time. The grid starts in the last qualifying order; use ▲ ▼ to change it. Then **Go to timing screen** and press `Space` for the lights.
4. When the session ends, the results screen shows the winner and the file is saved in `data/results/`.

### Keyboard on the timing screen

| Key | Action |
|---|---|
| `Space` | Start (lights for a race, countdown for qualifying) |
| `Esc` | Abort the start lights |
| `Shift` + `1`-`4` | +1 lap for the car in that slot |
| `Alt` + `1`-`4` | -1 lap for that car |
| `1`-`4` | Simulation keyboard mode: that car crosses the line |

DNF and End session are on-screen buttons with a confirm step.

### Simulation mode

On the Home screen, choose:
- **Keyboard**: keys `1`-`4` make a car cross the line.
- **Auto**: each car laps on its own every 10-15 s.

### Camera and tags

1. **Print the tags**: Garage, then **Print tag sheet** (or open `http://127.0.0.1:8000/tags`). Print at 100% scale and check the black square measures 15 mm. Cut each card on the grey line and fix it flat on top of its car.
2. **Check the camera** the first time you plug it in:
   ```
   PYTHONPATH=src .venv/bin/python -m camera.check 1 10
   ```
   (`1` is the camera number, `10` the seconds.) It prints the real resolution, frame rate and detection time, and which tags it sees. Camera 0 is usually the MacBook's built-in camera.
3. **Camera setup** (Home, then **Camera setup**): pick the camera and press **Open camera**. Click the start and the end of the start/finish line on the image, flip the direction so the red arrow points the way the cars drive, and press **Save line**. Roll each car under the camera: it should show as "seen".
4. On Home, press **Use camera**. Laps are now counted by the camera. If it stops sending images, the timing screen shows a warning and you can add laps with `Shift`+`1`-`4`.

The camera looks for AprilTag 25h9 tags (IDs 0 to 34) in a strip around the line. Bright, even light keeps the tags sharp on fast cars.

### If the app stops mid-race

Every event is written to `data/sessions/` as it happens. On the next start,
the Home screen shows **Recover**, which turns the interrupted session into a
results file.

## Run the tests

```
./test.sh
```

Property-based tests use a fixed seed by default. To run them with random
seeds and more examples:

```
HYPOTHESIS_PROFILE=dev ./test.sh
```

If a property test fails, the output shows the smallest failing case and a
`@reproduce_failure(...)` line you can paste above the test to replay it.

## Project layout

```
src/race_engine/     Unit 1: rules, start light timing, clock, results files, session log
src/app/             Unit 2: session service, setup store, simulator, web server
src/app/static/      the web page (HTML, CSS, JavaScript, no build step)
src/camera/          Unit 3: capture, tag detection, line crossing, tag sheet, camera check tool
tests/race_engine/   race engine tests
tests/app/           app tests
tests/camera/        camera tests (synthetic frames, no camera needed)
data/                created when the app runs: cars.json, settings.json, results/, sessions/
aidlc-docs/          requirements, design and plans
```

Set `F1_TRACKER_DATA=/some/folder` to keep data somewhere else.
