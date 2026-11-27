# Domain Entities: Unit 1 Race Engine

All times are seconds (decimal) on the shared Clock unless marked "wall clock". The engine never reads a clock; every input carries its time.

## Car
Comes from the Setup Store (Unit 2). Read-only inside the engine.

| Field | Type | Notes |
|---|---|---|
| id | text | Stable identifier |
| number | integer | Race number, unique, for example 4, 81 |
| driver_name | text | For example "Lando Norris" |
| driver_code | text | 3 letters, for example NOR |
| team | text | For example McLaren |
| team_color | text | Color for the tower stripe |
| tag_id | integer | AprilTag ID, unique |

## RaceSettings

| Field | Type | Rule |
|---|---|---|
| car_ids | list of car id | 1 to 4, unique, all registered |
| grid_order | list of car id | Same cars as car_ids, each once; first is pole |
| laps | integer | 1 to 100 |
| jump_start_penalty_s | decimal | 0 to 60 |
| min_lap_time_s | decimal | 0.5 to 60; default 5 |

## QualifyingSettings

| Field | Type | Rule |
|---|---|---|
| car_ids | list of car id | 1 to 4, unique, all registered; this order is the fallback order for cars without a time |
| duration_s | decimal | 60 to 1800; default 180 |
| min_lap_time_s | decimal | 0.5 to 60; default 5 |

## Event (session event log)
The engine stores every accepted input as an event, in arrival order. Standings are always recalculated from the log.

| Kind | Fields | Session type |
|---|---|---|
| SEQUENCE_STARTED | time | Race |
| SEQUENCE_ABORTED | time | Race |
| LIGHTS_OUT | time | Race |
| QUALIFYING_STARTED | time | Qualifying |
| CROSSING | car_id, time, origin (camera, sim, manual) | Both |
| LAP_REMOVED | car_id, time of the removal request | Both |
| DNF | car_id, time | Both |
| ENDED | time | Both |
| TICK | time | Both (not stored; only moves "now") |

## Derived: CarProgress (per car, recalculated)

| Field | Meaning |
|---|---|
| start_crossed | Race: the car has crossed the line since the sequence began (jump or start crossing) |
| start_crossing_time | Race: time of that crossing |
| jump_start | Race: crossed during the start sequence |
| penalty_s | Race: jump_start_penalty_s if jump_start, else 0 |
| lap_crossings | Ordered list of crossings that completed a lap |
| laps | Number of completed laps |
| lap_times | One per completed lap |
| lap_eligible | Per lap: true if the lap time can count for best lap, fastest lap and qualifying ranking |
| best_lap | Fastest eligible lap, or none |
| last_crossing_time | Time of the most recent counted crossing (start or lap), or none |
| finished | Race: took the chequered flag. Qualifying: crossed after time zero |
| dnf | Retired |

## Derived: Lap

| Field | Meaning |
|---|---|
| number | 1, 2, 3, ... |
| start_time | Race lap 1: lights out. Otherwise the previous counted crossing |
| end_time | The crossing that completed it |
| time | end_time - start_time |
| eligible | false if its start or end crossing was added by hand; else true |

## SessionSnapshot (output)

| Field | Meaning |
|---|---|
| session_type | race or qualifying |
| status | Race: READY, SEQUENCE, RUNNING, CHEQUERED, FINISHED. Qualifying: READY, RUNNING, OVERTIME, FINISHED |
| clock | Race: time since lights out. Qualifying: time left (0 in OVERTIME) |
| lights_on | Race in SEQUENCE: 1 to 5. Otherwise 0 |
| lap_display | Race: leader's current lap and total, for example 7/10 |
| final_lap | true while the FINAL LAP banner shows |
| chequered | true once the chequered flag is out |
| fastest_lap | car_id and time of the session's fastest eligible lap, or none |
| rows | StandingRow list in position order |

## StandingRow (output)

| Field | Meaning |
|---|---|
| position | 1 to number of cars |
| car_id | |
| laps | Completed laps |
| last_lap | Time of the latest lap, or none |
| last_lap_color | purple, green or none |
| last_lap_manual | true if the latest lap was added by hand |
| best_lap | Best eligible lap, or none |
| best_lap_purple | true if this is the session's fastest lap |
| gap | "LEADER", seconds, "+N LAP(S)", or none |
| interval | seconds, "+N LAP(S)", or none |
| jump_start | true if flagged |
| penalty_s | Penalty to apply in the final classification |
| finished | Race: took the flag. Qualifying: session done for this car |
| dnf | Retired |

## Classification (output, when finished)

| Field | Meaning |
|---|---|
| rows | position, car_id, laps, total_time (race, penalty included) or best_lap (qualifying), penalty_s, gap, status (classified or DNF) |
| winner_car_id | Race: first in classification. Qualifying: pole |
| fastest_lap | car_id and time |

## SessionResult (results file content)

| Field | Meaning |
|---|---|
| started_at | Wall clock date and time |
| session_type | race or qualifying |
| settings | RaceSettings or QualifyingSettings |
| cars | Car list as used in the session |
| events | The full event log |
| laps_per_car | Every lap per car with time and eligible flag |
| penalties | Per car |
| dnfs | Car ids |
| classification | Classification |

## Relationships
- A session has one settings object, 1 to 4 cars, and one event log.
- Each car has zero or more laps, derived from its crossings.
- Snapshot and Classification are calculated from settings + cars + event log only.
- A SessionResult is a frozen copy of a finished session.
