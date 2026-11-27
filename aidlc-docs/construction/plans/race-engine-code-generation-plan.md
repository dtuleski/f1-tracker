# Code Generation Plan: Unit 1 Race Engine

This plan is the single source of truth for Unit 1 code generation. Steps are done in order and ticked when finished.

## Unit Context
- **Workspace root**: /Users/diego.tuleski/dev/f1-tracker (greenfield, monolith with modules)
- **Code location**: `src/race_engine/`, tests in `tests/race_engine/`
- **Stories (primary)**: US-7, US-10, US-11, US-12, US-13, US-14, US-15, US-16 (race-logic parts). Supports US-6, US-8, US-9 (settings validation, start light timing)
- **Depends on**: nothing (standard library only, NFR-M2)
- **Used by**: Unit 2 (Session Service, simulator, server), Unit 3 (shared types, Clock)
- **Interfaces provided**: Race Engine methods (component-methods.md plus `abort_sequence`), Start Sequence plan, Clock, Results Store `save`/`load`, session log append/replay
- **Data owned**: results files in `data/results/`, session logs in `data/sessions/`
- **Design inputs**: functional-design (business-rules.md, domain-entities.md, business-logic-model.md), nfr-requirements (nfr-requirements.md, tech-stack-decisions.md)
- **Not in this unit**: API layer, frontend, database (N/A), camera

## Design Note
The Start Sequence is split in two: the pure timing plan (light times, random hold, lights out time) lives here so it can be tested; the timer that fires the steps in real time belongs to the Session Service in Unit 2, which runs inside the web server's event loop.

## Steps

### Step 1: Project structure setup
- [x] Initialize a git repository and add `.gitignore` (`.venv/`, `data/`, `__pycache__/`, `.pytest_cache/`, `.hypothesis/`)
- [x] `pyproject.toml`: project name, Python 3.11, pytest settings (`pythonpath = ["src"]`, test paths)
- [x] `requirements-dev.txt`: pytest and Hypothesis pinned after an install check (runtime dependencies are added in Units 2 and 3)
- [x] `test.sh`: creates `.venv` if missing, installs dev requirements, runs all tests with the Hypothesis `ci` profile
- [x] Package folders `src/race_engine/` and `tests/race_engine/` with `__init__.py`

### Step 2: Domain types and validation
- [x] `src/race_engine/models.py`: Car, RaceSettings, QualifyingSettings, Event kinds, Lap, StandingRow, SessionSnapshot, ClassificationRow, Classification, SessionResult (frozen dataclasses) and status enums (domain-entities.md)
- [x] `src/race_engine/validation.py`: BR-01 to BR-03 settings validation with readable error messages; defaults
- [x] Traceability: US-6, US-8 (validation parts)

### Step 3: Clock
- [x] `src/race_engine/clock.py`: monotonic `now()` and wall-clock `wall_time()`; a fake clock for tests

### Step 4: Start sequence timing
- [x] `src/race_engine/start_sequence.py`: `plan_start(t0, rng)` returning the five light times and lights-out time (BR-22); `lights_on_at(t0, t)` (BR-21)
- [x] Traceability: US-9 (timing part)

### Step 5: Race recalculation
- [x] `src/race_engine/race.py`: replay of a race event log (business-logic-model.md section 4): start, jump start, start crossing, minimum lap time, laps, manual laps and eligibility, removals, DNF, chequered flag, finishing, end and cancel (BR-20 to BR-44, BR-70 to BR-74)
- [x] Positions, gaps, intervals (BR-50 to BR-54), fastest lap and colors (BR-60 to BR-63), classification (BR-80 to BR-83)
- [x] Traceability: US-10, US-11, US-12, US-13, US-14, US-15

### Step 6: Qualifying recalculation
- [x] `src/race_engine/qualifying.py`: replay of a qualifying log: out lap, timed laps, time zero and OVERTIME, lap in progress, finish, retire, ranking and tie-break, gaps (BR-90 to BR-100)
- [x] Traceability: US-7

### Step 7: Race Engine facade
- [x] `src/race_engine/engine.py`: `RaceEngine` with `new_race`, `new_qualifying`, `start_sequence_began`, `abort_sequence`, `lights_out`, `start_qualifying`, `crossing`, `add_lap`, `remove_last_lap`, `mark_dnf`, `tick`, `end_session`, `snapshot`, `is_finished`, `is_cancelled`, `classification`, `to_result`, `events` (BR-04 to BR-11)
- [x] `src/race_engine/formatting.py`: time and gap display (BR-110)

### Step 8: Results files and session log
- [x] `src/race_engine/serialization.py`: SessionResult and events to and from plain JSON data
- [x] `src/race_engine/results_store.py`: `save(result)` to `data/results/` with app-generated file names (NFR-S3), `load(path)`, `list_results()` (BR-120, BR-121)
- [x] `src/race_engine/session_log.py`: append one JSON line per event with flush (NFR-R1); find unfinished logs; rebuild an engine from a log for recovery (NFR-R2)
- [x] Traceability: US-16

### Step 9: Example-based tests
- [x] `tests/race_engine/test_validation_examples.py`
- [x] `tests/race_engine/test_start_sequence_examples.py`
- [x] `tests/race_engine/test_race_examples.py`: every Given/When/Then for US-10 to US-15 and the worked example (business-logic-model.md section 5)
- [x] `tests/race_engine/test_qualifying_examples.py`: US-7 criteria
- [x] `tests/race_engine/test_formatting_examples.py`
- [x] `tests/race_engine/test_results_store_examples.py`: US-16, session log and recovery

### Step 10: Property-based tests
- [x] `tests/race_engine/engine_strategies.py`: shared generators for cars, settings, race logs, qualifying logs and results (PBT-07)
- [x] `tests/conftest.py`: Hypothesis `ci` profile (derandomized) and `dev` profile (PBT-08)
- [x] `tests/race_engine/test_engine_properties.py`: TP-02 to TP-12, TP-14
- [x] `tests/race_engine/test_start_sequence_properties.py`: TP-13
- [x] `tests/race_engine/test_results_store_properties.py`: TP-01

### Step 11: Performance check
- [x] `tests/race_engine/test_performance.py`: snapshot of 4 cars and 100 laps under 5 ms on average (NFR-P1)

### Step 12: Documentation
- [x] `README.md`: what the project is, requirements, `./test.sh`, project layout (start command added in Unit 2)
- [x] `aidlc-docs/construction/race-engine/code/code-summary.md`: files created, public interface, rule-to-code map, test list

### Step 13: Run the tests
- [x] Run `./test.sh` and fix failures until all tests pass (full Build and Test stage comes after all units)

## Story Traceability Checklist
- [x] US-7 Run qualifying (rules)
- [x] US-10 Penalize a jump start
- [x] US-11 Count laps and time them (rules)
- [x] US-12 Follow the timing tower (positions, gaps, colors)
- [x] US-13 Final lap and chequered flag (rules)
- [x] US-14 Correct laps and retire a car (rules)
- [x] US-15 See the results (classification)
- [x] US-16 Keep a results file

## Scope
13 steps, about 12 source files and 12 test files.
