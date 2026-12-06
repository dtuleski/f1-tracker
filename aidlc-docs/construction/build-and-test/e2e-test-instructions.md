# End-to-End Test Instructions (manual)

These checks need a person and a browser, and Part B needs the camera. Tick each item.

## Part A: Race Day in Simulation (no camera)

Start with `./run.sh`, press **Full screen**.

- [ ] **Garage**: add #4 NOR (McLaren, tag 0) and #81 PIA (McLaren, tag 1). Picking "McLaren" in Team fills the papaya color. Adding a car with number 4 again shows "Number 4 is already used by NOR".
- [ ] **Qualifying**: 1 minute. On the timing screen press `Space`; the countdown runs. Press `2`, wait, press `2` again: PIA gets a lap time. Same for NOR. After 0:00, press `1` and `2` once more: the results screen shows pole.
- [ ] **Race setup**: the grid starts in the qualifying order; ▲ ▼ change it. Set 3 laps.
- [ ] **Start lights**: `Space` lights five reds one per second, then all go out. Press `Esc` during the lights once to abort, then `Space` again.
- [ ] **Jump start**: during the lights press `2`. PIA shows "JUMP +5s".
- [ ] **Laps**: press `1` and `2` to cross. Lap times show to thousandths; the fastest lap is purple, a personal best green.
- [ ] **Final Lap and flag**: FINAL LAP appears when the leader starts lap 3; the chequered flag when the leader finishes; the other car finishes at its next crossing.
- [ ] **Results**: the winner and the penalty are applied (PIA's +5 s). The file name is shown and appears on Home under Saved results.
- [ ] **Corrections**: in a new race, `Shift+1` adds a lap (marked M), `Alt+1` removes it. DNF asks for confirmation and moves the car to the bottom.
- [ ] **Readability**: from 3 m away, positions, codes, laps and gaps are readable.
- [ ] **Refresh**: reload the browser mid-race: the timing screen comes back with the same standings.
- [ ] **Crash recovery**: mid-race, stop the app with `Ctrl+C` and start it again. Home shows "Recover"; pressing it saves a results file.
- [ ] **Auto mode**: on Home choose Auto, run a race: cars lap every 10 to 15 s on their own.

## Part C: Slow-Motion Video Test (iPhone)
- [ ] **Film**: iPhone above the line, Slo-mo, 5 passes at slow, medium and full speed.
- [ ] **Send**: AirDrop to the Mac; the app shows about 240 fps and no warning (if it warns, resend with Options, All Photos Data).
- [ ] **Line**: on the first frame click both ends of the line; the arrow points the way the cars go.
- [ ] **Run**: progress counts up; the report lists one row per pass with the right car.
- [ ] **Counts**: passes counted match the passes filmed in the arrow's direction. Note the fastest read speed and the frames read at full speed.
- [ ] **No laps**: during and after the test, no laps appear in any session.

## Part F: Commentary
- [ ] **Intro**: set up a race: the lead voice (British) welcomes and names the pole sitter; the expert (another voice) adds a line.
- [ ] **Start**: lights on, lights out are called; a jump start is called with its penalty.
- [ ] **Race**: overtakes, fastest laps, the final lap and the winner are called within a second or two; the strip on the timing screen shows the last two lines.
- [ ] **Quiet spells**: during a long lap the expert talks about the gap or lap speed.
- [ ] **Voice off**: C (or the button) stops the voice at once; the text keeps going; the choice survives a reload.
- [ ] **Reload**: reloading mid-race doesn't replay old lines.
- [ ] **Premium voices**: download two English (Premium) voices, press Look for new voices on Home: they appear with a star and are picked; Test voices speaks both.

## Part E: Light Gate (iPhone)
- [ ] **Switch**: Camera setup, Identify cars by: Light gate. Camera and line stay the same; Car colors shows the cars as "not learned" (own learned cars).
- [ ] **Set up**: line across the middle; Empty track; Learn NOR and VER with a box around each whole car.
- [ ] **Seen**: each car under the camera shows "seen" with one green circle.
- [ ] **Laps**: qualifying with both cars, 5 laps each: each gets 5 laps, no extra, steady lap times.
- [ ] **Hands**: reposition a car by hand at the line for a few seconds: no lap.

## Part D: Color Mode (iPhone)
- [ ] **Switch**: Camera setup, Identify cars by: Color. The camera number and the line stay the same; the preview turns color.
- [ ] **Empty track**: with no cars in the picture, press Empty track: "Empty track taken at ..." appears.
- [ ] **Teach**: put NOR on the track, Learn NOR, drag a box around it; same for VER. Both show "learned". Esc cancels a box.
- [ ] **Lamp**: with a lamp on the line and no car, nothing shows as "seen"; a car driving through the light is seen once.
- [ ] **Seen**: hold NOR and VER under the camera: each shows "seen" with one green circle on the car (never two).
- [ ] **Look-alikes refused**: teach PIA too; Car colors says PIA looks like NOR, and qualifying with NOR and PIA using the camera is refused.
- [ ] **One car alone**: drive VER alone 5 laps: only VER gets laps. Then NOR alone.
- [ ] **Laps**: qualifying with NOR and VER, drive slow, medium and full speed passes; count what is counted.
- [ ] **Back to tags**: switch to AprilTag between sessions: tags are used again; switching during a session is refused.

## Part B: First Camera Test at the Track (when the Arducam arrives)

- [ ] **Tags**: print the tag sheet at 100%; the black square measures 15 mm. Mount a card flat on top of each car.
- [ ] **Camera check**: `PYTHONPATH=src .venv/bin/python -m camera.check 1 15` (try 0, 1, 2 to find the Arducam). Write down resolution, fps and detection ms.
- [ ] **Mount**: camera overhead about 40 cm above a 60 cm wide track (30 cm for a 40 cm track), looking straight down at the line.
- [ ] **Camera setup**: open the camera, click both ends of the line on the image, flip the direction so the arrow points the way cars drive, save.
- [ ] **Seen check**: hold each car under the camera: it shows "seen".
- [ ] **Slow pass**: push a car slowly across the line: "last pass" shows many frames; one lap is counted.
- [ ] **Race speed pass**: drive across at full speed 10 times. Write down how many were counted and the "last pass" frame counts. If any are missed: add light, lower the camera, or print 18-20 mm tags.
- [ ] **Side by side**: drive two cars across together: both counted.
- [ ] **Race**: on Home press **Use camera**, run a 5-lap race. Compare lap counts with what you saw.
- [ ] **Unplug**: unplug the camera mid-race: the timing screen shows the camera warning; plug it back in: it reconnects.
