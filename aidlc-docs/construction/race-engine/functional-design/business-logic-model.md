# Business Logic Model: Unit 1 Race Engine

Rule numbers (BR-xx) refer to business-rules.md. Entities refer to domain-entities.md.

## 1. Approach: Event Log and Recalculation

The engine stores every input as an event and recalculates all standings from the full log whenever asked. With at most 4 cars and 100 laps this is instant.

Why:
- **Corrections are simple**: +1 lap, -1 lap and DNF are just more events. Positions, gaps, colors, Final Lap and chequered flag stay consistent (BR-44).
- **Deterministic**: the same log always gives the same result (BR-10). Tests replay scripted logs.
- **Results file**: the log is saved with the result, so any race can be replayed later.

Addition to the application design: the Race Engine gets an `abort_sequence(time)` method (BR-23), used when the Race Director cancels the start lights.

## 2. Race State Machine

```
READY --start_sequence_began--> SEQUENCE --lights_out--> RUNNING --first car completes N laps--> CHEQUERED
  ^                                |                        |                                       |
  +--------abort_sequence----------+                        +------------end_session--------------->+
                                                                                                    |
CHEQUERED --all cars finished or DNF, or end_session--> FINISHED                                    |
RUNNING --all cars DNF--> FINISHED  <---------------------------------------------------------------+

end_session in READY or SEQUENCE: race cancelled (not classified, not saved)
```

| Status | Crossings mean |
|---|---|
| READY | ignored (BR-20) |
| SEQUENCE | jump start (BR-25) |
| RUNNING | start crossing or lap completion (BR-26, BR-30, BR-31) |
| CHEQUERED | as RUNNING, and the car is then finished (BR-72) |
| FINISHED | ignored (BR-06) |

## 3. Qualifying State Machine

```
READY --start_qualifying--> RUNNING --time zero reached--> OVERTIME --every car finished or DNF, or end_session--> FINISHED
                               |                                                                                      ^
                               +---------------------------------end_session------------------------------------------+
```

| Status | Crossings mean |
|---|---|
| READY | ignored |
| RUNNING | first crossing starts a timed lap (BR-91); later ones complete laps (BR-92) |
| OVERTIME | completes the lap in progress, or just ends the car's session (BR-94, BR-95); the car is then finished |
| FINISHED | ignored |

## 4. Recalculation Algorithm (race)

Input: settings, cars, event log, `now`.

1. Sort events by time (stable, ties keep arrival order). Drop LAP_REMOVED targets: for each LAP_REMOVED, remove that car's most recent lap-completing crossing among events before it (BR-41).
2. Walk events in order, keeping status and per-car progress:
   - SEQUENCE_STARTED: status SEQUENCE, remember t0.
   - SEQUENCE_ABORTED: status READY, clear jump starts.
   - LIGHTS_OUT: status RUNNING, remember t1.
   - CROSSING for car c at time t:
     - READY: ignore.
     - SEQUENCE: mark jump start once; mark start_crossed (BR-25).
     - RUNNING or CHEQUERED: ignore if c is DNF or finished. If c has not start_crossed and origin is not manual: this is the start crossing (no minimum lap time). Otherwise, ignore if t - last counted crossing < min lap time (manual crossings are exempt). Else complete a lap (if c had no start crossing and origin is manual, treat the start as lights out, BR-40).
     - After a lap completion: if status RUNNING and c reached N laps, status CHEQUERED and c finished (BR-71). If status was already CHEQUERED before this crossing, c finished (BR-72).
   - DNF: mark c retired.
   - ENDED: status FINISHED (or cancelled if before lights out).
   - After each event: if status is RUNNING or CHEQUERED and every car is finished or DNF, status FINISHED.
3. Build laps per car with times and eligibility (BR-32, BR-42).
4. Order cars (BR-50); compute gaps and intervals at the line (BR-52, BR-53).
5. Fastest lap and colors (BR-60 to BR-63).
6. Banners: Final Lap (BR-70), chequered (BR-71).
7. Lights on from t0 and `now` while in SEQUENCE (BR-21).

Qualifying uses the same walk with the rules in BR-90 to BR-99, and ranking by best eligible lap (BR-97).

## 5. Worked Example (race, 3 laps, min lap 5 s, penalty 5 s)

Grid: NOR, PIA. Events:

| Time | Event | Result |
|---|---|---|
| 100.0 | sequence started | lights 1 |
| 103.5 | PIA crosses | PIA jump start, +5 s penalty, start crossed |
| 105.9 | lights out | race clock 0.000 |
| 106.3 | NOR crosses | NOR start crossing, 0 laps |
| 117.9 | PIA crosses | PIA lap 1 = 12.000 (from lights out) |
| 118.4 | NOR crosses | NOR lap 1 = 12.500; gap +0.500 |
| 130.1 | PIA crosses | PIA lap 2 = 12.200 |
| 130.0 | NOR crosses (arrives late, earlier time) | NOR lap 2 = 11.600, purple; sorted by time, NOR crossed first, so NOR leads; PIA gap +0.100. FINAL LAP banner (leader has 2 of 3) |
| 141.8 | NOR crosses | NOR lap 3 = 11.800, chequered flag, NOR finished |
| 142.0 | PIA crosses | PIA lap 3 = 11.900, finished; race FINISHED |

Classification:
- **NOR**: total 141.8 - 105.9 = 35.900, P1.
- **PIA**: total 142.0 - 105.9 = 36.100, plus 5.000 = 41.100, P2, +5.200.
- **Fastest lap**: NOR 11.600.

## 6. Start Sequence Logic

- Light k (1 to 5) at t0 + (k - 1).
- Hold = random in [0.2, 3.0] from an injectable random source.
- Lights out at t0 + 4 + hold.
- Abort before lights out cancels the remaining steps.

## 7. Results File Logic

- On FINISHED (not cancelled), `to_result(started_at)` freezes settings, cars, event log, laps, penalties, DNFs and classification into a SessionResult.
- Results Store writes it to `data/results/` and can read it back exactly (BR-121). The file format is chosen in NFR Requirements.

## 8. Testable Properties

Property-based testing is in partial mode: rules PBT-02, PBT-03, PBT-07, PBT-08 and PBT-09 are enforced. Each property below names its category.

| ID | Component | Category | Property |
|---|---|---|---|
| TP-01 | Results Store | Round-trip (PBT-02) | For any valid SessionResult, `load(save(r)) == r` |
| TP-02 | Race Engine | Round-trip (PBT-02) | For any race log where the car is still racing (not finished, not DNF) and the session is not finished, adding a manual lap and then removing the last lap gives the same snapshot as before |
| TP-03 | Race Engine | Invariant (PBT-03) | Positions are exactly 1..n, each car appears once |
| TP-04 | Race Engine | Invariant (PBT-03) | Down the tower, non-DNF cars have non-increasing laps; within equal laps, last crossing time is non-decreasing; DNF cars are at the bottom |
| TP-05 | Race Engine | Invariant (PBT-03) | For every car, the sum of its lap times equals its last lap completion time minus lights out |
| TP-06 | Race Engine | Invariant (PBT-03) | Every non-manual lap time is at least the minimum lap time |
| TP-07 | Race Engine | Invariant (PBT-03) | No car has more laps than the race laps |
| TP-08 | Race Engine | Invariant (PBT-03) | The fastest lap equals the minimum eligible lap time over all cars; at most one row has best_lap_purple; a manual lap is never purple |
| TP-09 | Race Engine | Invariant (PBT-03) | Gaps and intervals in seconds are never negative; the leader shows LEADER |
| TP-10 | Race Engine | Invariant (PBT-03) | A jump-started car's classified total equals its raw total plus the penalty, whatever the number of crossings during the sequence |
| TP-11 | Race Engine | Invariant (PBT-03) | After FINISHED, any further event leaves snapshot and classification unchanged |
| TP-12 | Race Engine | Invariant (PBT-03) | Qualifying ranking is sorted by best eligible lap; cars without a time come last in settings order |
| TP-13 | Start Sequence | Invariant (PBT-03) | Lights out is always between t0 + 4.2 and t0 + 7.0 |
| TP-14 | Race Engine | Commutativity (advisory) | Delivering the same timed crossings in a different arrival order gives the same snapshot |

### Generators (PBT-07)
Shared, reusable generators:
- **Car**: unique numbers 1 to 99, 3-letter codes, unique tag IDs.
- **Race settings**: 1 to 4 cars, laps 1 to 20, min lap time 3 to 8 s, penalty 0 to 10 s.
- **Race log**: lights out, then per car a sequence of lap times drawn around 10 to 15 s (Q1 C), with optional extras: crossings during the sequence, duplicate crossings closer than the minimum, missed crossings, manual add/remove, DNF, early end.
- **Qualifying log**: duration 60 to 300 s, crossings around 10 to 15 s apart, including laps in progress at time zero.
- **SessionResult**: built by running a generated log through the engine.

### Example-based tests (PBT-10, advisory)
Every Given/When/Then in US-7, US-10 to US-16 becomes an example-based test, plus the worked example in section 5.
