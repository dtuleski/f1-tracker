# User Stories

Organized in race-day order. Acceptance criteria use Given / When / Then. Personas: P1 Race Director (Dad), P2 Driver (Son). See personas.md.

---

## Before the Race Day

### US-17: Start the app with one command
**As** the Race Director, **I want** to start the app with one command, **so that** I'm at the timing screen in seconds.
- Given the app is installed, when I run the start command, then the timing UI opens in the browser on the MacBook.
- Given there is no internet connection, when I start the app, then every feature still works.
- Given the app is running, when another device on the network tries to open it, then it cannot connect.

*Covers: FR-16, NFR Local only*

### US-1: Register cars and drivers
**As** the Race Director, **I want** to register each car once, **so that** I don't re-enter them every race.
- Given the car list is empty, when I add a car with number 4, driver "Lando Norris", code NOR, team McLaren, team color and tag ID, then it appears in the car list.
- Given 4 cars are registered, when I try to add a fifth, then the app tells me the limit is 4.
- Given a car uses a tag ID or race number, when I try to give another car the same tag ID or number, then the app refuses and says which car already has it.
- Given cars are registered, when I restart the app, then the same cars are still there.
- Given a car is registered, when I edit or delete it, then the change is saved.

*Covers: FR-1*

### US-2: Print tag cards
**As** the Race Director, **I want** to print the AprilTags for my cars at the right size, **so that** I can make the cards that go on top of the cars.
- Given cars are registered, when I open the tag sheet, then it shows one tag per car at the chosen printed size, labelled with the car number and driver code.
- Given I print the sheet at 100% scale, when I measure a tag, then it matches the size shown on the sheet.

*Covers: FR-3*

### US-5: Use simulation mode
**As** the Race Director or Driver, **I want** to run sessions without a camera, **so that** we can try the app before the camera arrives.
- Given simulation keyboard mode is on, when I press the key assigned to a car, then a crossing is recorded for that car at that moment.
- Given simulation auto mode is on, when the race starts, then each simulated car laps at its own pace with small random variation.
- Given simulation mode is on, when we run qualifying or a race, then start lights, jump start, penalties, Final Lap, chequered flag, corrections, results and saving all behave as with the camera.

*Covers: FR-15*

---

## Track Setup

### US-3: Place the camera and the line
**As** the Race Director, **I want** to see the camera image and place the start/finish line on it, **so that** crossings are detected where the real line is.
- Given the camera is plugged in, when I open camera setup, then I see the live image and the measured frame rate.
- Given the live image is shown, when I drag the line ends onto the track's start/finish line and set the race direction, then the line is drawn on the image and saved.
- Given the camera is not connected, when I open camera setup, then the app says no camera is found and offers simulation mode.

*Covers: FR-4*

### US-4: Check every car's tag
**As** the Race Director or Driver, **I want** to see that the camera recognizes each car, **so that** we know laps will count before we start.
- Given the camera setup screen is open, when a car with a tag is placed under the camera, then its tag is outlined and labelled with the car number and driver code.
- Given two cars are under the camera side by side, when both tags are visible, then both are labelled separately.
- Given a registered car's tag has not been seen, when I look at the pre-session check, then that car is marked "not seen".

*Covers: FR-3, FR-4*

---

## Qualifying

### US-6: Set up qualifying
**As** the Race Director or Driver, **I want** to choose the cars and the length of qualifying, **so that** the session fits our time.
- Given cars are registered, when I pick the cars and set qualifying to 3 minutes, then the qualifying screen shows those cars and a 3:00 countdown ready to start.
- Given I don't want to qualify, when I go straight to race setup, then I can set the grid order myself.

*Covers: FR-2, FR-13*

### US-7: Run qualifying
**As** a Driver, **I want** my fastest lap to decide my grid slot, **so that** qualifying matters like in F1.
- Given qualifying has started, when a car crosses the line for the first time, then its first timed lap starts and no lap time is recorded yet.
- Given a car has started a timed lap, when it crosses the line again, then a lap time is recorded and its best lap updates if faster.
- Given two cars set the same best lap time, when the order is calculated, then the car that set it first is ahead.
- Given the countdown reaches zero, when a car that was on a timed lap crosses the line, then that lap counts and the car's session ends.
- Given the countdown has reached zero, when every car has crossed the line once more or I press "End session", then qualifying ends.
- Given a car has no lap time at the end, when the order is calculated, then it is placed behind all cars with a time.
- Given qualifying has ended, when I open race setup, then the grid order is the qualifying order and I can still change it.

*Covers: FR-13, FR-5, FR-10, FR-2*

---

## The Race

### US-8: Set up the race
**As** the Race Director or Driver, **I want** to set the laps, cars, grid and jump start penalty, **so that** each race is the way we want it.
- Given cars are registered, when I set 10 laps, pick the cars, order the grid and set a 5-second jump start penalty, then the race screen shows the cars in grid order with "LAP 0/10".
- Given I set 0 laps or no cars, when I try to continue, then the app tells me what is missing.
- Given a minimum lap time is shown with a default, when I change it, then crossings by the same car closer together than that are ignored.

*Covers: FR-2, FR-5*

### US-9: Start with F1 lights
**As** a Driver, **I want** a real F1 start sequence, **so that** the start feels like F1 and nobody knows exactly when to go.
- Given the race is ready, when the Race Director presses the start button or key, then the five red lights come on one per second.
- Given all five lights are on, when a random hold between 0.2 and 3 seconds has passed, then all lights go out and the race clock starts at 0.000.
- Given the start sequence has begun, when I look at the screen, then it is obvious the race has not started yet.

*Covers: FR-6*

### US-10: Penalize a jump start
**As** the Race Director, **I want** a car that crosses before lights out to be penalized, **so that** starts are fair.
- Given the start sequence has begun and lights are not out, when a car crosses the line, then the car is flagged "Jump start", a "+5s" badge appears next to it, and the crossing does not count as a lap.
- Given a car has a 5-second penalty, when it finishes the race 3 seconds ahead of the next car, then in the final classification it drops behind that car.
- Given no car crosses before lights out, when the race starts, then no penalties are shown.

*Covers: FR-7*

### US-11: Count laps and time them
**As** a Driver, **I want** every lap counted and timed, **so that** I know my laps and my pace.
- Given lights are out at 0.000 and the car starts just behind the line, when it crosses the line at 0.400, then that is its start crossing and it still has 0 laps.
- Given the car made its start crossing, when it crosses again at 12.512, then it has 1 lap and a lap 1 time of 12.512 (from lights out).
- Given a car completed lap 1 at 12.512, when it crosses again at 24.900, then it has 2 laps and a last lap of 12.388.
- Given two cars cross side by side, when both tags are detected, then each car gets its own lap and time.
- Given a car crossed less than the minimum lap time ago, when it is detected on the line again, then no lap is added.

*Covers: FR-5, FR-8*

### US-12: Follow the timing tower
**As** a Driver, **I want** a live F1-style timing tower, **so that** I can see where I am while driving.
- Given a race is running, when I look at the tower, then each row shows position, team color, number, driver code, laps, last lap, best lap, gap to leader and interval, in text large enough to read from a distance.
- Given two cars have the same laps, when positions are calculated, then the car that crossed the line earlier is ahead.
- Given the leader has 5 laps and another car has 4, when the other car crosses, then its gap shows "+1 LAP".
- Given a car sets the fastest lap of the race, when the lap is recorded, then that lap time shows in purple and the car is marked as fastest lap holder.
- Given a car beats its own best lap but not the overall fastest, when the lap is recorded, then that lap time shows in green.
- Given a crossing is recorded, when the tower updates, then it changes within about 0.2 seconds.

*Covers: FR-9, FR-10, NFR UI update speed*

### US-13: Final lap and chequered flag
**As** a Driver, **I want** to see the Final Lap and the chequered flag, **so that** the end of the race is exciting and clear.
- Given a 10-lap race, when the leader completes lap 9, then a "FINAL LAP" banner shows.
- Given the leader completes lap 10, when the crossing is recorded, then the chequered flag shows and the leader is shown as the winner on the road.
- Given the chequered flag is out, when any other car next crosses the line, then that car is finished, even if it is one or more laps down.
- Given a car is finished, when it crosses the line again, then nothing changes.

*Covers: FR-11*

### US-14: Correct laps and retire a car
**As** the Race Director, **I want** to fix missed or double laps and retire a car, **so that** one detection mistake doesn't spoil the race.
- Given the camera missed a crossing, when I press "+1 lap" for that car, then a lap is added at the current time and positions, gaps and colors update.
- Given a lap was counted twice, when I press "-1 lap" for that car, then its most recent lap is removed and everything recalculates.
- Given a car has 0 laps, when I press "-1 lap", then nothing changes.
- Given a car crashed out, when I mark it DNF, then it moves to the bottom of the tower marked "DNF" and the race no longer waits for it to finish.
- Given a race is running, when I press "End race", then the race ends and the results screen shows the current order.

*Covers: FR-12, FR-11*

---

## After the Race

### US-15: See the results
**As** a Driver, **I want** a results screen, **so that** I can see who won and by how much.
- Given every car has finished or is DNF, when the race ends, then a results screen shows the winner, the full classification with gaps, penalties applied, DNFs at the bottom, and the fastest lap with its driver.
- Given a jump start penalty changes the order, when the results are shown, then the winner is the first car after penalties.

*Covers: FR-11, FR-7*

### US-16: Keep a results file
**As** the Race Director, **I want** every session saved to a file, **so that** we can look back at our races.
- Given a qualifying session or race ends, when the results screen appears, then a file with date, session type, settings, cars, every lap, penalties, DNFs and classification is saved in the results folder.
- Given a results file was saved, when it is read back, then it gives exactly the same data that was saved.

*Covers: FR-14*

---

## Requirements Coverage

| Requirement | Stories |
|---|---|
| FR-1 Car and Driver Setup | US-1 |
| FR-2 Session Setup | US-6, US-7, US-8 |
| FR-3 Car Identification | US-2, US-4 |
| FR-4 Camera Setup and Line Calibration | US-3, US-4 |
| FR-5 Line Crossing Detection | US-7, US-8, US-11 |
| FR-6 Start Sequence | US-9 |
| FR-7 Jump Start | US-10, US-15 |
| FR-8 Lap Counting and Timing | US-11 |
| FR-9 Positions and Gaps | US-12 |
| FR-10 Leaderboard | US-7, US-12 |
| FR-11 Final Lap and Finish | US-13, US-14, US-15 |
| FR-12 Manual Lap Correction | US-14 |
| FR-13 Qualifying | US-6, US-7 |
| FR-14 Saving Results | US-16 |
| FR-15 Simulation Mode | US-5 |
| FR-16 Running the App | US-17 |

## INVEST Check
- **Independent**: each story can be built and tested on its own once the core timing logic exists; simulation mode (US-5) lets race stories be tested without the camera.
- **Negotiable**: details like key bindings, colors and default minimum lap time are left to design.
- **Valuable**: each story maps to something the Race Director or Driver sees or does.
- **Estimable and Small**: each story covers one screen or one rule.
- **Testable**: every story has Given / When / Then criteria with concrete values where timing is involved.
