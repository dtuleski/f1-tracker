# Business Rules: Unit 1 Race Engine

Decisions used: requirements.md, stories.md, and the Unit 1 plan answers (Q1 C: laps of 10-15 s, default minimum lap time 5 s; Q2 A: hand-added laps don't count for timing; Q3 A: no corrections after the end; Clarification 1 A: cars start just behind the line).

---

## Validation

- **BR-01 Race settings**: 1 to 4 cars, each registered and listed once; grid order contains exactly those cars; laps 1 to 100; jump start penalty 0 to 60 s; minimum lap time 0.5 to 60 s. Invalid settings are rejected with the reason.
- **BR-02 Qualifying settings**: 1 to 4 cars, each registered and listed once; duration 60 to 1800 s; minimum lap time 0.5 to 60 s.
- **BR-03 Defaults**: minimum lap time 5 s; qualifying 180 s; jump start penalty 5 s; laps 10.
- **BR-04 Unknown car**: an event for a car not in the session is rejected.
- **BR-05 Out-of-order command**: a command that doesn't fit the status (for example lights out before the sequence started) is rejected with the reason.
- **BR-06 After the end**: once the status is FINISHED, every further event is ignored and nothing changes (Q3 A).

## Event Handling

- **BR-10 Event log**: every accepted event is stored. Standings are recalculated from the whole log, processing events in time order (ties keep arrival order). The same log always gives the same result.
- **BR-11 Ignored crossings**: a crossing that a rule says to ignore is kept in the log with the reason (for troubleshooting) but has no effect.

## Race: Start

- **BR-20 Ready**: before the sequence starts, crossings are ignored (cars are being placed).
- **BR-21 Sequence**: `start_sequence_began(t0)` sets status SEQUENCE. Lights on = min(5, whole seconds since t0 + 1).
- **BR-22 Start light timing** (Start Sequence component): light 1 at t0, then one more each second, all five at t0 + 4. Lights out at t0 + 4 + hold, where hold is a random value between 0.2 and 3.0 s. The random source can be fixed for tests.
- **BR-23 Abort**: aborting the sequence returns to READY and clears jump start flags.
- **BR-24 Lights out**: `lights_out(t1)` sets status RUNNING. The race clock is time - t1.
- **BR-25 Jump start**: a crossing during SEQUENCE (t0 ≤ time < t1) flags the car "Jump start" and sets its penalty to the configured value. It does not count as a lap. Further crossings during the sequence change nothing; the penalty is applied once.
- **BR-26 Start crossing**: cars start just behind the line. A car's first counted crossing after lights out is its start crossing and does not complete a lap. A car flagged jump start already crossed the line, so its first counted crossing after lights out completes lap 1.

## Race: Laps

- **BR-30 Counted crossing**: a crossing after lights out counts if the car is in the race, not DNF, not finished, and at least the minimum lap time has passed since the car's previous counted crossing. The start crossing is exempt from the minimum (it happens right after lights out). For a car that jump-started, the minimum for lap 1 is measured from lights out.
- **BR-31 Lap completion**: every counted crossing after the start crossing completes one lap.
- **BR-32 Lap times**: lap 1 runs from lights out to the end of lap 1. Lap k (k ≥ 2) runs from the end of lap k-1 to the end of lap k.
- **BR-33 Total race time**: time of the car's last lap completion minus lights out. Penalty added only in the final classification.

## Race: Manual Corrections

- **BR-40 Add lap**: `add_lap(car, t)` adds a crossing at t with origin "manual" that completes a lap. If the car has no start crossing yet, it is treated as having started at lights out.
- **BR-41 Remove lap**: `remove_last_lap(car)` removes the car's most recent lap-completing crossing (camera, sim or manual). With 0 laps, nothing changes. The start crossing is never removed.
- **BR-42 Timing eligibility** (Q2 A): a lap whose start or end crossing is manual is not eligible for best lap, fastest lap or qualifying ranking. It still counts for laps and position. Its time is shown with a "manual" marker.
- **BR-43 DNF**: `mark_dnf(car, t)` retires the car. Its crossings after t are ignored. DNF cannot be undone.
- **BR-44 Corrections recalculate everything**: positions, gaps, colors, Final Lap, chequered flag and finishing are recalculated from the log, so a correction can move or withdraw the chequered flag if the session hasn't ended.

## Race: Positions and Gaps

- **BR-50 Order**: non-DNF cars first, sorted by (1) more laps, (2) earlier last counted crossing (start crossing counts for cars on 0 laps), (3) cars with no crossing at all, in grid order. DNF cars last, sorted by more laps, then earlier last crossing.
- **BR-51 Before any crossing**: the tower shows grid order.
- **BR-52 Gap to leader**: measured at the line. For a car with k laps whose k-th lap ended at time C: count how many laps the leader had completed by C (call it m). If m - k ≥ 1, gap is "+N LAP" or "+N LAPS" with N = m - k. Otherwise gap = C - (time the leader completed lap k). The leader shows "LEADER". Cars with 0 laps show no gap.
- **BR-53 Interval**: same as BR-52, measured against the car directly ahead instead of the leader.
- **BR-54 Gaps update at the line**: a car's gap and interval only change when it crosses the line (or after a correction).

## Race: Colors and Fastest Lap

- **BR-60 Fastest lap**: the smallest eligible lap time of any car, DNF cars included. On a tie, the lap set first wins.
- **BR-61 Purple**: the fastest lap holder's best lap is purple. A car's last lap is purple if it is the fastest lap.
- **BR-62 Green**: a car's last lap is green if it is eligible, equals the car's personal best, and is not the fastest lap.
- **BR-63 No color**: other laps, and manual laps, have no color.

## Race: Final Lap and Finish

- **BR-70 Final Lap**: the FINAL LAP banner shows while the leader has completed laps - 1 and the chequered flag is not out. In a 1-lap race it shows from lights out.
- **BR-71 Chequered flag**: the first car to complete the set number of laps takes the chequered flag; status becomes CHEQUERED and that car is finished.
- **BR-72 Others finish**: after the chequered flag, each unfinished, non-DNF car is finished at its next counted crossing (that crossing is processed normally first). Laps down don't matter.
- **BR-73 After finishing**: crossings by a finished car are ignored.
- **BR-74 Race end**: status becomes FINISHED when every car is finished or DNF, or when `end_session` is called. Ending before lights out cancels the race: it is not classified or saved.

## Race: Classification

- **BR-80 Order**: classified (non-DNF) cars by more laps, then smaller total race time plus penalty. A penalty never moves a car across a lap difference. Cars with 0 laps after all cars with laps, in grid order. DNF cars last, by more laps then earlier last crossing.
- **BR-81 Gap**: same laps as the winner: total plus penalty minus the winner's total plus penalty. Fewer laps: "+N LAP(S)".
- **BR-82 Winner**: first car in the classification (penalties applied).
- **BR-83 Early end**: if the race was ended with `end_session`, unfinished cars are classified with the laps and times they have.

## Qualifying

- **BR-90 Start**: `start_qualifying(ts)` sets RUNNING. Time zero is ts + duration. Time left = max(0, time zero - now).
- **BR-91 Out lap**: a car's first counted crossing after ts starts its first timed lap; it does not complete a lap.
- **BR-92 Timed laps**: every later counted crossing completes a lap; the lap time is the time since the previous counted crossing. The minimum lap time applies between counted crossings.
- **BR-93 Time zero**: when time reaches time zero (by any event or tick), status becomes OVERTIME.
- **BR-94 Lap in progress** (CQ2 A): in OVERTIME, a car that crossed the line at least once before time zero is on a timed lap; its next counted crossing completes that lap, the lap counts, and the car is finished.
- **BR-95 No lap in progress**: in OVERTIME, a car that had not crossed before time zero is finished at its next crossing, which records no lap.
- **BR-96 Qualifying end**: FINISHED when every car is finished or retired (DNF), or when `end_session` is called.
- **BR-97 Ranking**: by best eligible lap, smallest first. On a tie, the car that set it first is ahead. Cars without an eligible lap go after, in settings order.
- **BR-98 Qualifying gaps**: gap = car's best minus pole's best; interval = car's best minus the best of the car ahead. Cars without a time show none.
- **BR-99 Qualifying corrections**: add lap, remove lap and retire work as in BR-40 to BR-43. Retire ends the session for that car and keeps its times.
- **BR-100 Grid from qualifying**: when qualifying ends, its ranking is the default grid order for the next race.

## Display

- **BR-110 Time format**: lap times and gaps display to thousandths (for example 12.388, +0.452), rounded to the nearest millisecond. Laps over 60 s display as m:ss.sss. Internal values are not rounded.

## Results File

- **BR-120 Save on finish**: when a session becomes FINISHED (not cancelled), a SessionResult is produced for saving.
- **BR-121 Exact copy**: reading a saved file gives back exactly the SessionResult that was saved.
