# F1 Tracker

**Formula 1 style timing for small RC F1 cars, running on a MacBook with one overhead camera.**

I built this to race RC F1 cars at home with my son. An overhead camera watches the start/finish line
and recognises each car, either by a small AprilTag card on top or by the car's own colors, and the
MacBook screen becomes an F1 timing wall: five red start lights, a live timing tower with gaps, purple
and green lap times and lap speeds, the FINAL LAP banner, the chequered flag and a results screen.

No Raspberry Pi, no extra screen, no cloud: one MacBook, one camera, one command to start.

> **Status (December 2026):** in use with **1:24 scale** cars (a McLaren and a Red Bull) and an
> **iPhone** as the camera, with the **light gate**: on a 3-minute test it counted 20 of 21 passes with
> the right names and no false counts. AprilTags work for slow passes; at full speed they blur, with the iPhone and with the Arducam
> until its exposure can be set short (next step). 1:41 cars should work too but haven't been tried.
> Two commentators call each race and qualifying out loud. 300 automated tests.

---

## Features

**Race weekend**
- Optional **qualifying**: timed session, fastest lap takes pole, a lap already started when the clock hits zero still counts, and the result becomes the race grid.
- **F1 start lights**: five reds one second apart, then lights out after a random 0.2 to 3 s hold.
- **Jump start detection** with a time penalty you choose, applied in the final classification.
- **Final Lap** banner, **chequered flag**, and every other car finishes at its next crossing, as in F1.
- **DNF** and **End session** with a confirm step.

**Timing tower**
- Position, team color, number, driver code, laps, last lap, best lap, last lap speed (km/h), gap to leader and interval.
- Gaps measured at the line, `+1 LAP` for lapped cars.
- Purple for the fastest lap of the session, green for a personal best.
- Sized to read from 2 to 4 m on a 13" MacBook screen.

**Commentary**
- Two commentators, a lead and an expert, call the race and qualifying out loud like an F1 broadcast: lights out, overtakes, fastest laps, gaps closing, the final lap, the flag, jump starts, pole changes and the clock. Built-in phrases and the Mac's own voices (the browser's voices on Windows and Linux), so it's free and works offline. **C** or the button on the timing screen turns the voice off. For far less robotic voices, download English **(Premium)** voices (System Settings, Accessibility, Spoken Content, System Voice, Manage Voices) and pick them under **Home, Commentary voices**, where you also choose how much they talk (Quiet, Normal, Chatty). On Windows, open the app in Microsoft Edge to pick its **Natural** voices there (they need the internet).

**Lap counting**
- **Camera, by AprilTag**: AprilTag 25h9 tags read in a strip around the start/finish line; each crossing is timed to the moment the tag was on the line (interpolated between frames).
- **Camera, light gate** (recommended with an iPhone): like a timing beam. Anything new on the track near the line is a car, timed when its nose reaches the line, then named by the colors of the whole car. Dark cars, blur and hands are handled. Needs a color camera.
- **Camera, by color**: finds patches of each car's learned colors. Kept for comparison; the light gate is more precise.
- **Simulation**: press `1` to `4` to make a car cross, or let simulated cars lap on their own. Handy for trying everything before the camera is mounted.
- **Hand corrections**: `Shift+1-4` adds a missed lap, `Alt+1-4` removes a double count. Hand-added laps never steal the fastest lap or pole.

**Reliability**
- Every event is written to disk as it happens. If the app or the Mac stops mid-race, the next start offers to **recover** the laps into a results file.
- A browser refresh mid-race loses nothing.
- If the camera drops out, the timing screen warns you and you can keep counting laps by hand.
- Each finished session is saved as a JSON file.

**Setup**
- **Garage** for up to 4 cars (number, driver, 3-letter code, team, team color, tag ID).
- **Camera setup** screen: live image, click two points to place the line, an arrow for the driving direction, measured frame rate, a "seen / not seen" check per car, AprilTag or color, Empty track and car colors.
- **Printable tag sheet** at true size in millimetres.
- **Track length** in race and qualifying setup for lap speeds.
- **Slow-motion video test**: run an iPhone Slo-mo clip through the same detection code and get a report per pass.

---

## What You Need

| Item | Notes |
|---|---|
| A computer | Built on a MacBook Air M1. Also runs on Windows; Linux should work but hasn't been tried. The timing screen is the computer's own display. |
| Python 3.11 or newer | `python3 --version` (Windows: `py --version`) |
| A camera | **iPhone** (macOS Continuity Camera, iOS 16 or later) for color mode; it is what I race with now. Or an **Arducam OV9281** USB global shutter camera (100 fps, black-and-white, so tags only). Not needed for simulation. |
| Overhead mount | A tripod with an arm or a small gantry, looking straight down at the line. |
| Printed tags | For AprilTag mode: one card per car (printed by the app), flat on top of the car. |
| RC F1 cars | Used with 1:24 scale cars; meant to work down to 1:41 on a 30 to 60 cm wide track. Color mode works best with cars of clearly different colors. |
| Light | Bright, even, white light on the line. A warm lamp tints the carpet; take the empty track again under it. |

---

## Quick Start

```bash
git clone https://github.com/dtuleski/f1-tracker.git
cd f1-tracker
./run.sh
```

On Windows, in PowerShell, start it with `.\run.ps1` instead.

The first run creates a virtual environment in `.venv/` and installs the dependencies. The app then
runs at `http://127.0.0.1:8000/` and opens your browser. Only your own computer can reach it. Press **Full
screen** on the Home screen, and `Ctrl+C` in the terminal to stop.

> Keep the project out of iCloud-synced folders such as `~/Documents`. When the disk is nearly full,
> macOS offloads files from those folders and every start becomes slow. A folder like `~/dev` is fine.

**Try it without a camera:**
1. **Garage**: add two cars, for example #4 NOR and #81 PIA (McLaren, tags 0 and 1).
2. **Race**: pick both cars, 3 laps, **Go to timing screen**.
3. Press `Space` for the lights, then press `1` and `2` to make the cars cross the line.

---

## How It Works

```mermaid
flowchart LR
    CAM["Camera: iPhone or USB"] --> MODE{"Identify cars by"}
    MODE -->|AprilTag| DET["Tag detector"]
    MODE -->|Color| COL["Color detector"]
    MODE -->|Light gate| GATE["Light gate: change, nose, name"]
    EMPTY["Empty track and learned car colors"] --> COL
    EMPTY --> GATE
    GATE --> SES
    DET --> LINE["Line crossing detector"]
    COL --> LINE
    LINE --> PASS["One pass, one car"]
    SIM["Simulator"] --> SES["Session service"]
    PASS --> SES
    SES --> ENG["Race engine"]
    ENG --> SES
    SES --> WEB["Local web server"]
    WEB --> UI["Browser timing screen"]
    UI --> WEB
    SES --> FILES["Results and session log"]
```

1. The **camera** sends its frames (1280x720 from an iPhone, up to 1280x800 from the Arducam). Camera setup chooses how cars are identified.
2. **By AprilTag**: the **tag detector** looks for tags only in a strip around the start/finish line, which keeps each frame to a few milliseconds.
3. **By color**: the **color detector** keeps only the colored pixels that differ from the **empty track** picture, so carpet, shadows and lamp light are ignored. Colored parts close together are one car, named after the **learned car colors** (taught by drawing a box around each car) that match best. Blurred cars still keep their colors, which is why this works where tags fail.
4. The **line crossing detector** follows each car from frame to frame and reports "car X crossed at time T" once per pass, in the driving direction, timed to the moment it was on the line.
5. **Light gate**: everything near the line that differs from the empty track is a car (dark parts too). The crossing is timed when its nose reaches the line; when the pass is over the whole car's colors are compared with the taught cars, weighing the colors in which they differ. Long stays at the line (hands, a crash) and shapes like neither car are ignored; a shape longer than 1.6 cars is two cars nose to tail.
6. **One pass, one car**: in color mode, if a blurred car is named as two cars crossing at the same time and place, only the name read in more frames is kept.
7. The **simulator** sends the same messages, so the rest of the app can't tell the difference.
8. The **race engine** keeps a log of every event (lights, crossings, corrections, DNFs) and recalculates the standings from it. A correction is just one more event, so positions, gaps, colors and the chequered flag always stay consistent.
9. The **web server** pushes the standings (with lap speeds when a track length is set) to the browser after every event, about 10 times a second during a session.

The race engine uses only the Python standard library and never reads a clock: every event carries its
time. That makes the rules easy to test, and the same log always gives the same result.

---

## Race Day

1. **Garage**: add each car. Tag IDs are 0 to 34; the Garage suggests a free one.
2. **Qualifying** (optional): pick cars and minutes, **Go to timing screen**, press `Space`.
3. **Race**: pick cars, laps, jump start penalty and minimum lap time. The grid starts in the last qualifying order; use ▲ ▼ to change it. **Go to timing screen**, press `Space` for the lights.
4. When the session ends, the results screen shows the winner, the classification with penalties and the fastest lap. The file is saved in `data/results/`.
5. **Lap speed**: enter the **Track length** in meters in Race or Qualifying setup. The timing screen shows the speed of each car's last lap and the results screen the speed of its fastest lap, in km/h (laps added by hand have none). Leave it at 0 to hide speeds.

### Keyboard on the Timing Screen

| Key | Action |
|---|---|
| `Space` | Start (lights for a race, countdown for qualifying) |
| `Esc` | Abort the start lights |
| `C` | Commentary voice on or off |
| `Shift` + `1`-`4` | +1 lap for the car in that slot |
| `Alt` + `1`-`4` | -1 lap for that car |
| `1`-`4` | Simulation keyboard mode: that car crosses the line |

The slot numbers are shown on the control strip at the bottom, for example `1 NOR`, `2 PIA`.

### The Rules It Follows

- Cars line up just behind the line. The first crossing after lights out is the start, not a lap. Lap 1 is timed from lights out.
- A crossing during the start lights is a **jump start**: the car is flagged and gets the penalty once.
- Crossings closer together than the **minimum lap time** (default 5 s) are ignored, so one pass can't count twice.
- Positions: more laps first; on equal laps, whoever crossed the line first.
- The first car to complete the race distance takes the **chequered flag**; every other car finishes at its next crossing, however many laps down.
- Penalties are applied in the final classification and never move a car past a lap difference.
- **Qualifying**: the first crossing starts the first timed lap; cars are ranked by best lap; on a tie, whoever set it first is ahead.

The full rule set, with a worked example, is in
[`aidlc-docs/construction/race-engine/functional-design/business-rules.md`](aidlc-docs/construction/race-engine/functional-design/business-rules.md).

---

## Camera and Tags

### 1. Print the tags
Open **Garage, Print tag sheet** (or `http://127.0.0.1:8000/tags`). Print at **100% scale** (not "fit to
page") and check that the black square measures 15 mm. Cut each card on the grey line and fix it flat
on top of its car. Sizes from 10 to 25 mm are available; go bigger if fast passes are missed.

### 2. Check the camera
The first time you plug it in:

```bash
PYTHONPATH=src .venv/bin/python -m camera.check 1 10
```

On Windows, in PowerShell: `$env:PYTHONPATH = "src"; .\.venv\Scripts\python.exe -m camera.check 1 10`

`1` is the camera number and `10` the number of seconds. It prints the real resolution, video format,
frame rate and detection time, and the tags it sees. Camera numbers follow the order the computer lists
the cameras and can change when one is plugged in or reconnects, so check the image in Camera setup.

### 3. Mount it
The Arducam's lens sees about 70 degrees across, so for the camera to cover the track width:

| Track width at the line | Camera height above the track | Pixels per mm (approx.) |
|---|---|---|
| 40 cm | about 29 cm | 3.2 |
| 60 cm | about 43 cm | 2.1 |

At 2 pixels per mm, a 15 mm tag is about 30 pixels across, which is enough to read. Bright, even light
helps keep tags sharp on fast cars.

### 4. Place the line
**Home, Camera setup**: pick the camera and press **Open camera**. Click the start and the end of the
start/finish line on the image, flip the direction so the red arrow points the way the cars drive, and
press **Save line**. Roll each car under the camera: it should show as "seen".

### 5. Race with it
On Home, press **Use camera**. Laps are now counted by the camera.

### Test tag reading at speed with an iPhone
An iPhone can stand in for the camera (macOS Continuity Camera shows it as camera 0 or 1), but at about
24 fps indoors moving tags blur, so it only counts slow passes. To check whether the tags can be read at
race speed, film passes in **Slo-mo** (240 fps) and test the clip:

1. Hold the iPhone above the line and film a few passes in Slo-mo.
2. AirDrop the video to the Mac. If the app says the video isn't slow motion, AirDrop it again with
   **Options, All Photos Data** turned on.
3. **Camera setup, Test a slow-motion video**: choose the file, click both ends of the line on the first
   frame, flip the arrow to the driving direction, enter the tag size and press **Run test**.
4. The report shows, for each pass, whether it was counted, how many frames the tag was read in, the
   longest run of missed frames, the tag size in pixels and the fastest speed at which the tag was read.

The test never adds laps to a session and can't run while a session is running.

### Light gate (iPhone, recommended)
1. **Camera setup**: open the iPhone camera and set **Identify cars by: Light gate (whole car)**.
2. Place the line **across the middle of the picture**, ending at the track edges, and save it.
3. Take every car out of the picture and press **Empty track**.
4. For each car: put it on the track, press **Learn** and drag a box around the **whole** car.
5. Keep nothing within about 15 cm of the lens, and turn off Center Stage and Reactions (Control Center, Video Effects).
6. Take the empty track and teach again when the light changes or the camera moves.

### Identify cars by color (iPhone)
This is how I race now. Turn on **Continuity Camera** on the iPhone (Settings, General, AirPlay &
Continuity), keep it near the Mac, and it shows up in Camera setup as another camera.

**Camera setup, Identify cars by: Color** finds the cars by their paint instead of tags. Color still
works when the image is blurred, so it counts faster passes than tags on the iPhone. The selected camera
and the line stay the same when you switch, so you can go back to AprilTags at any time (the Arducam is
black-and-white and can only use tags).

1. Open the camera and save the line. End the line at the track edges, not on a wall or rail that
   reflects the cars, and put it across the middle of the image.
2. Under **Car colors**, take every car out of the picture and press **Empty track**. From then on the
   app ignores anything that looks like the empty track, such as carpet tinted by a lamp.
3. Put a car on the track, press **Learn** for it and drag a box around the part that differs most
   between the cars (the rear wing worked best for a McLaren and a Red Bull). Do the same for
   each car. Take the empty track and teach again when the light changes or the camera moves.
4. Cars that look alike to the camera (two McLarens) can't race together by color; the app says so.
5. Set the **minimum lap time** below your fastest lap (on a small track 1.5 to 3.5 s).
6. Smaller cars (1:41) cover fewer pixels: bring the camera closer or box the whole car if learning says
   the car looks too small.

The slow-motion video test uses the same choice, so you can compare both methods on one clip.

---

## Your Data

| Path | What |
|---|---|
| `data/cars.json` | The garage |
| `data/settings.json` | Defaults (incl. track length), camera line and mode, learned car colors, last qualifying order |
| `data/empty-track.png` | The empty track picture for color mode |
| `data/video-test/` | The latest slow-motion video |
| `data/results/` | One JSON file per finished session: settings, every lap, penalties, DNFs, classification |
| `data/sessions/` | One log per session, written as it runs; used for crash recovery |

`data/` is not tracked by git. Set `F1_TRACKER_DATA=/some/folder` to keep it somewhere else.

---

## Tests

```bash
./test.sh                          # all 300 tests, about 40 seconds
HYPOTHESIS_PROFILE=dev ./test.sh   # property-based tests with random seeds and more examples
```

On Windows, in PowerShell, run `.\test.ps1` instead.

- **Example-based tests** check every acceptance criterion in the user stories: jump starts, lapped cars, the chequered flag, qualifying at time zero, corrections, recovery and more.
- **Property-based tests** ([Hypothesis](https://hypothesis.readthedocs.io/)) generate hundreds of random races per test and check rules that must always hold: positions are always 1 to n, lap times add up to race time, a results file reads back exactly, a straight pass across the line counts exactly once, and so on.
- **Camera tests** render AprilTags and synthetic top views of a McLaren and a Red Bull (including a warm lamp spot on the line) into frames and move them across the line, so no camera is needed.

If a property test fails, the output shows the smallest failing case and a `@reproduce_failure(...)`
line you can paste above the test to replay it.

---

## Project Layout

```
src/race_engine/     race and qualifying rules, start light timing, results files, session log
src/app/             session service, garage and settings, simulator, web server
src/app/static/      the web page: plain HTML, CSS and JavaScript, no build step
src/camera/          capture, tag detection, color identification, line crossing, slow-motion video test, tag sheet, camera check tool
tests/               tests for each part
aidlc-docs/          requirements, user stories, design, plans and test instructions
run.sh, test.sh      start the app, run the tests (run.ps1, test.ps1 on Windows)
```

**Stack**: Python 3.11, [OpenCV](https://opencv.org/) (camera and AprilTag detection),
[FastAPI](https://fastapi.tiangolo.com/) and Uvicorn (local web server with WebSocket updates),
pytest and Hypothesis (tests).

---

## How It Was Built

The project was built with an AI assistant following the AI-DLC (AI-Driven Development Life Cycle)
workflow: requirements and user stories first, then application design, then three units (race engine,
app, camera), each with its own design, code and tests. Everything is in [`aidlc-docs/`](aidlc-docs/):

- [Requirements](aidlc-docs/inception/requirements/requirements.md) and [user stories](aidlc-docs/inception/user-stories/stories.md)
- [Application design](aidlc-docs/inception/application-design/application-design.md)
- [Race engine rules](aidlc-docs/construction/race-engine/functional-design/business-rules.md) and [camera rules](aidlc-docs/construction/camera/functional-design/business-rules.md)
- [Build and test instructions](aidlc-docs/construction/build-and-test/), including a [race-day checklist](aidlc-docs/construction/build-and-test/e2e-test-instructions.md)
- Later additions, each with the measurements behind it: [commentary](aidlc-docs/construction/commentary/commentary-design.md), [light gate](aidlc-docs/construction/light-gate/functional-design/light-gate-design.md), [identify cars by color](aidlc-docs/construction/color-id/functional-design/color-id-design.md), [slow-motion video test](aidlc-docs/construction/video-test/functional-design/video-test-design.md), [lap speed](aidlc-docs/construction/average-speed/average-speed-design.md)

---

## Limitations and Ideas

**Known limits and next steps**
- **Tags at full speed**: an iPhone's live feed is about 24 fps with a long exposure, and tags stop being read above about 0.3 m/s (0.8 m/s in 240 fps slow motion). The Arducam needs a short manual exposure (about 1/1000 s) and bright light; setting its exposure from macOS is the next step.
- **Color mode**: two cars of the same color can't be told apart; two cars nose to tail can merge for a few frames; take the empty track and teach again when the light changes, because the iPhone sets its own exposure and color balance.
- **1:41 cars** haven't been tried yet.
- **Windows**: tested with a laptop webcam and a Logitech BRIO (1280x720 at 30 fps). Each system uses its own camera layer: AVFoundation on macOS, DirectShow on Windows, V4L2 on Linux. The iPhone as a camera (Continuity Camera) only works on a Mac, and the commentary speaks with the browser's voices on Windows and Linux. Linux hasn't been tried.
- Known small bugs: after the camera drops out it doesn't always reconnect (restart the app); `Ctrl+C` doesn't always stop the app; starting it twice opens a second copy on the next port.

**Out of scope for now**
- Sector times (needs more timing points than one camera).
- A physical LED start light.
- More than 4 cars.
- F1 knockout qualifying (Q1, Q2, Q3).
- A history screen and personal bests across races.
- Sounds.

---

## License

[MIT](LICENSE) © 2026 Diego Tuleski
