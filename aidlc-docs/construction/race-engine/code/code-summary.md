# Code Summary: Unit 1 Race Engine

## Files Created

### Project
- `.gitignore`, `pyproject.toml`, `requirements-dev.txt` (pytest 9.2.0, Hypothesis 6.170.22), `test.sh`, `README.md`

### Source (`src/race_engine/`)
| File | Purpose | Rules |
|---|---|---|
| `models.py` | Immutable domain types and enums | domain-entities.md |
| `validation.py` | Settings validation and defaults | BR-01 to BR-03 |
| `clock.py` | `SystemClock` (monotonic) and `FakeClock` for tests | C4 |
| `start_sequence.py` | `plan_start`, `lights_on_at` | BR-21, BR-22 |
| `state.py` | Per-car progress, event ordering, fastest lap, lap colors | BR-10, BR-60 to BR-63 |
| `race.py` | Race replay, positions, gaps, classification | BR-20 to BR-83 |
| `qualifying.py` | Qualifying replay and ranking | BR-90 to BR-99 |
| `engine.py` | `RaceEngine` facade, `EngineError` | BR-04 to BR-11, BR-120 |
| `formatting.py` | Lap time, gap, clock and countdown text | BR-110 |
| `serialization.py` | Domain types to and from JSON data | BR-121 |
| `results_store.py` | Save, load and list results files in `data/results/` | BR-120, BR-121, NFR-S3 |
| `session_log.py` | Crash-safe JSON-lines session log, find unfinished, recover | NFR-R1, NFR-R2 |
| `__init__.py` | Public exports | |

### Tests (`tests/`)
| File | Kind | Covers |
|---|---|---|
| `conftest.py` | Hypothesis profiles `ci` (derandomized) and `dev` | PBT-08 |
| `race_engine/engine_helpers.py` | Example fixtures (NOR, PIA, VER, HAD) | |
| `race_engine/engine_strategies.py` | Shared generators: cars, race and qualifying scenarios | PBT-07 |
| `race_engine/test_race_examples.py` | Example | US-10 to US-15, worked example, BR-04 to BR-06, BR-74 |
| `race_engine/test_qualifying_examples.py` | Example | US-7 |
| `race_engine/test_validation_examples.py` | Example | BR-01 to BR-03 |
| `race_engine/test_start_sequence_examples.py` | Example | BR-21, BR-22 |
| `race_engine/test_formatting_examples.py` | Example | BR-110 |
| `race_engine/test_results_store_examples.py` | Example | US-16, session log and recovery (NFR-R1, NFR-R2) |
| `race_engine/test_engine_properties.py` | Property | TP-02 to TP-12, TP-14 |
| `race_engine/test_start_sequence_properties.py` | Property | TP-13 |
| `race_engine/test_results_store_properties.py` | Property | TP-01 |
| `race_engine/test_performance.py` | Example | NFR-P1 |

Result: 104 tests pass (`./test.sh`), in about 7 seconds. The same suite also passes with random seeds (`HYPOTHESIS_PROFILE=dev`).

## Public Interface (used by Units 2 and 3)

```
RaceEngine.new_race(settings, cars) / new_qualifying(settings, cars) / from_events(...)
  start_sequence_began(t), abort_sequence(t), lights_out(t), start_qualifying(t)
  crossing(car_id, t, origin), add_lap(car_id, t), remove_last_lap(car_id), mark_dnf(car_id, t)
  tick(t), end_session(t)
  snapshot(t) -> SessionSnapshot, classification() -> Classification
  status, is_finished(), is_cancelled(), is_over(), laps(car_id), events, ignored()
  add_listener(fn)  # called with each new Event (used to write the session log)
  to_result(started_at) -> SessionResult
plan_start(t0, rng) -> StartPlan, lights_on_at(t0, t)
ResultsStore(dir).save(result) / load(path) / list_results()
SessionLog.create(...).append(event) / close(outcome); find_unfinished(dir); recover(path, store)
SystemClock().now(), FakeClock
format_lap_time, format_gap, format_race_clock, format_countdown
```

## Deviations From the Plan
- The Start Sequence real-time timer is in Unit 2 (Session Service); this unit has the timing plan only. Noted in the plan.
- Session log tests are in `test_results_store_examples.py` instead of a separate `test_session_log_examples.py`.
- Shared test generators are in `engine_strategies.py` (not `strategies.py`) and helpers in `engine_helpers.py`, so test module names stay unique when the other units add tests.
- Jump-started cars have their minimum lap time measured from lights out, so lap 1 can never be shorter than the minimum (refines BR-30 for BR-26).

## PBT Compliance (partial mode)
| Rule | Status |
|---|---|
| PBT-02 Round-trip | Compliant: TP-01 (dict and file round-trip), TP-02 (add/remove lap) |
| PBT-03 Invariants | Compliant: TP-03 to TP-13, checked after every command |
| PBT-07 Generators | Compliant: domain generators for cars, settings, race and qualifying scenarios with jump starts, missed and double crossings, corrections, DNF, early end |
| PBT-08 Shrinking and reproducibility | Compliant: shrinking on; `ci` profile derandomized and used by `./test.sh`; failures print the example and `@reproduce_failure` |
| PBT-09 Framework | Compliant: Hypothesis in `requirements-dev.txt` |
| PBT-10 Complementary | Advisory, followed: example and property tests in separate files |
