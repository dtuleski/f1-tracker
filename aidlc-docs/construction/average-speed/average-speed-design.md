# Average Speed per Car: Requirements and Design

## Request (user, 2026-11-30)
"Can we add average speed per car? I can provide length as a parameter."

## Requirements
- **SP-01** Race setup and Qualifying setup have "Track length (meters)". 0 means not set: no speeds are shown. It is saved with the other defaults (0 to 1000 m).
- **SP-02** Average speed of a car = number of timed laps x track length / total time of those laps, in km/h with one decimal. Laps added by hand (Shift+1-4) have no real time and are left out. In a race, lap 1 is timed from lights out, so this is the usual race average.
- **SP-03** The timing screen and the results screen show an "Avg km/h" column when a length is set; it updates after every lap.
- **SP-04** The length is fixed when the session is set up; changing the default later doesn't change a running session.

## Design
| Part | File | Change |
|---|---|---|
| Defaults | `src/app/setup_store.py` | `track_length_m` (default 0), `check_track_length` |
| Session | `src/app/session_service.py` | `create_race` / `create_qualifying` take `track_length_m`, kept in `ActiveSession` |
| View | `src/app/snapshot_view.py` | `average_speed_kmh(laps, length)`; `avg_speed` in timing and classification rows; `track_length_m` in the session view |
| API | `src/app/server.py` | `track_length_m` in defaults, race and qualifying bodies |
| Page | `src/app/static/` | length inputs, "Avg km/h" column hidden when no length |

The race engine is unchanged. Not stored in results files (they keep laps and times, so speeds can be
worked out later).
