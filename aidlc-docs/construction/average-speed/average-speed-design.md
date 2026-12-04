# Average Speed per Car: Requirements and Design

## Request (user, 2026-11-30)
"Can we add average speed per car? I can provide length as a parameter."

## Requirements
- **SP-01** Race setup and Qualifying setup have "Track length (meters)". 0 means not set: no speeds are shown. It is saved with the other defaults (0 to 1000 m).
- **SP-02** Speed per lap = track length / lap time, in km/h with one decimal (changed on 2026-12-01 from one average over all laps, at the user's request). Laps added by hand (Shift+1-4) have no real time and no speed.
- **SP-03** When a length is set, the timing screen shows "Lap km/h", the speed of each car's last lap, and the results screen shows "Best lap km/h", the speed of its fastest timed lap.
- **SP-04** The length is fixed when the session is set up; changing the default later doesn't change a running session.

## Design
| Part | File | Change |
|---|---|---|
| Defaults | `src/app/setup_store.py` | `track_length_m` (default 0), `check_track_length` |
| Session | `src/app/session_service.py` | `create_race` / `create_qualifying` take `track_length_m`, kept in `ActiveSession` |
| View | `src/app/snapshot_view.py` | `lap_speed_kmh(lap, length)`, `lap_speeds(laps, length)`; `lap_speed` in timing rows, `best_speed` in classification rows; `track_length_m` in the session view |
| API | `src/app/server.py` | `track_length_m` in defaults, race and qualifying bodies |
| Page | `src/app/static/` | length inputs, "Lap km/h" and "Best lap km/h" columns hidden when no length |

The race engine is unchanged. Not stored in results files (they keep laps and times, so speeds can be
worked out later).
