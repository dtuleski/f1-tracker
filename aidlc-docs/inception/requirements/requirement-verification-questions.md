# Requirements Clarification Questions

**Status: All answered (2026-11-27). Answers are included in requirements.md.**

What I already have from you:
- Camera: Arducam OV9281 USB global shutter camera (120 fps), plugged straight into the MacBook Air M1.
- The program runs on the MacBook and the timing screen is the MacBook's own display.
- The UI has an F1 start light, lap counting per car, gaps in seconds, an F1-style leaderboard, and a race setup screen (lap count, cars).
- Cars today: McLaren #4 and #81. Red Bull (Verstappen, Hadjar) coming later.
- Cars are 1:41 scale (roughly 12–14 cm long, a few cm wide).

---

## Question 1
How should the software tell the cars apart?

Note: reading the painted race number with the camera is unreliable on a small car moving fast, and color won't work either: the OV9281 is black-and-white, and both McLarens (and both Red Bulls) share the same livery. A small printed AprilTag on each car is the reliable choice. In setup you link each tag to a car number, so the screen still shows "#4", "#81", and so on.

At 1:41 scale the tag would be about 1–1.5 cm square (a sticker on the engine cover or a tiny card behind the cockpit), with the camera mounted low over the line. That should work but needs a real test with the camera, so see Questions 12, 14 and 15.

A) AprilTag sticker on each car, linked to the car number in the setup screen (recommended)

B) A large printed race number on a white roof card, read by the camera (less reliable, may miss laps)

C) No camera recognition: I tap a key per car when it crosses the line (simplest, no camera needed)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 2
Where will the camera be mounted?

A) Overhead, looking straight down at the start/finish line (gantry or tripod with an arm)

B) On the side of the track, looking across the line

C) Not decided yet

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 3
The earlier design had a physical LED start light (NeoPixel bar + microcontroller). What do you want now?

A) On-screen start light only

B) On-screen start light now, with room to add the physical LED bar later

C) Both on-screen and physical LED bar from the start

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4
How does the race start relative to the line?

A) Cars line up behind the start/finish line; the clock starts at lights out and each crossing completes a lap

B) Cars line up past the line; the first crossing after lights out does not count as a lap

C) Let me choose in the race setup

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 5
How should the race end?

A) F1 style: when the leader completes the last lap the chequered flag shows, and every other car finishes when it next crosses the line

B) Each car finishes when it completes the lap count, no matter where the leader is

X) Other (please describe after [Answer]: tag below)

[Answer]: A - UI shows the winner

## Question 6
Real F1 shows 3 sector times per lap. With one camera, only the start/finish line can be timed. What do you want?

A) Lap times only (no sectors)

B) Lap times now, design so extra timing points (more cameras or sensors) can be added later

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 7
What is the most cars you expect in one race?

A) Up to 4

B) Up to 6

C) Up to 10

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 8
Which session types do you want?

A) Race only

B) Race and qualifying (fastest lap within a time limit sets the grid)

C) Race, qualifying and practice

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 9
The camera may occasionally miss a crossing or count one twice. How should that be handled?

A) Let me add or remove a lap for a car with a key or button during the race

B) No manual correction needed

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 10
Should race results be saved?

A) No, nothing saved after the race

B) Save each race's results to a file on the MacBook

C) Save results and show a history screen (past races, personal best laps)

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 11
Should the leaderboard show anything beyond position, car number, driver, team, laps, last lap, best lap, gap to leader, and interval to the car ahead?

A) That list is enough

B) Also add F1 extras: purple/green lap colors, "Final Lap" banner, fastest-lap highlight, chequered flag

C) B plus sounds (start-light beeps, lap beep, finish sound)

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 12
The camera isn't bought yet. Do you want a simulation mode so the app can be built and tested before it arrives?

A) Yes, add a simulation mode (fake cars lapping, or keyboard-triggered crossings)

B) No, I'll wait for the camera

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 13
How should the app look and run on the MacBook?

A) A full-screen page in the browser, served by a small program on the MacBook (simplest to build and change)

B) A native macOS app window

C) No preference, pick the simplest

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 14
How wide is the track at the start/finish line? (This sets how low the camera can hang and how big a tag must be.)

A) Under 30 cm

B) 30–60 cm

C) 60–100 cm

D) Over 100 cm

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 15
Is there a flat spot on top of the cars where a small square sticker could go?

A) Yes, at least about 1.5 x 1.5 cm (for example on the engine cover)

B) Only about 1 x 1 cm

C) No flat spot; I'd add a tiny card or mount on top

D) Not sure, I'll measure

X) Other (please describe after [Answer]: tag below)

[Answer]: C

## Question: Security Extensions
Should security extension rules be enforced for this project?

A) Yes — enforce all SECURITY rules as blocking constraints (recommended for production-grade applications)

B) No — skip all SECURITY rules (suitable for PoCs, prototypes, and experimental projects)

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question: Resiliency Extensions
Should the resiliency baseline be applied to this project?

This applies design-time best practices for fault tolerance, availability and recovery, based on the AWS Well-Architected Reliability Pillar. It does not certify any availability target.

A) Yes — apply the resiliency baseline as directional best practices (recommended for business-critical workloads)

B) No — skip the resiliency baseline (suitable for PoCs, prototypes, and experimental projects)

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question: Property-Based Testing Extension
Should property-based testing (PBT) rules be enforced for this project?

A) Yes — enforce all PBT rules as blocking constraints (recommended for projects with business logic, data transformations, serialization, or stateful components)

B) Partial — enforce PBT rules only for pure functions and serialization round-trips

C) No — skip all PBT rules (suitable for simple CRUD applications, UI-only projects, or thin integration layers)

X) Other (please describe after [Answer]: tag below)

[Answer]: B
