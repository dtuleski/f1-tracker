# Code Summary: Unit 2 App, UI and Simulation

## Files Created

### Project
- `requirements.txt` (fastapi 0.165.0, uvicorn 0.54.0, websockets 17.4)
- `run.sh`: one-command start (US-17)
- Updated: `requirements-dev.txt` (now includes runtime requirements and httpx2 2.16.2), `test.sh` (reinstalls when either requirements file changes), `pyproject.toml` (test helper folders on the path), `README.md`

### Unit 1 addition
- `src/race_engine/models.py`: `CrossingEvent(tag_id, time, origin)`, exported from `race_engine`

### Source (`src/app/`)
| File | Purpose | Design |
|---|---|---|
| `config.py` | Data folder, 127.0.0.1, ports 8000-8010 | NFR-S1 |
| `setup_store.py` | Garage (4-car limit, unique numbers and tags, field checks), defaults, camera settings, last qualifying order | C6, US-1 |
| `crossing_source.py` | Crossing source interface | C3 |
| `simulator.py` | Keyboard and auto modes | C3b, US-5 |
| `session_service.py` | Create, start lights timer, crossings, corrections, DNF, end, close, save results, default grid, session log, recovery, live update subscribers, 10 Hz ticks | C5, S1, S5, NFR-R1, NFR-R2 |
| `snapshot_view.py` | Snapshot and classification to page JSON with formatted text | C10 support |
| `server.py` | FastAPI routes, readable 400 errors, WebSocket `/ws` | C9, NFR-R4, NFR-R5 |
| `__main__.py` | Free port, start server, open browser | US-17 |
| `static/index.html` | Screens: Home, Garage, Qualifying Setup, Race Setup, Timing, Results; every button has a `data-testid` | C10 |
| `static/app.css` | Dark F1 look; key tower columns at least about 55 CSS px, others about 31 px; full-width lights and banners | NFR-U1 to U3 |
| `static/app.js` | Screens, forms, WebSocket with reconnect, tower, lights, banners, control strip, keyboard shortcuts, confirm dialogs | NFR-U4 |

### Tests (`tests/app/`)
| File | Kind | Covers |
|---|---|---|
| `app_helpers.py` | Fixtures: fake clock and sleep, service with NOR and PIA | |
| `test_setup_store_examples.py` | Example | US-1 |
| `test_setup_store_properties.py` | Property | cars and defaults file round-trip (PBT-02), Unit 1 generators reused (PBT-07) |
| `test_simulator_examples.py` | Example | US-5 |
| `test_session_service_examples.py` | Example | Full race in simulation, lights one by one, jump start, abort, cancel, qualifying default grid, corrections, DNF, readable errors, unknown tags, log-before-update, recovery |
| `test_snapshot_view_examples.py` | Example | Formatted rows, penalties, results view, countdown, lights |
| `test_server_examples.py` | Example | Page test IDs, garage and defaults API, race over API with WebSocket and refresh, qualifying grid, sim mode, errors, local-only address |

Result: 147 tests pass in about 9 seconds (`./test.sh`). Smoke run: `./run.sh` served the page and API on 127.0.0.1:8000 only.

## Deviations From the Plan
- The test client uses `httpx2` instead of `httpx`: Starlette 1.10 warns that `httpx` support is deprecated.
- Recovery has no separate list endpoint: the list of interrupted sessions is part of `/api/state` (and every live update), which the Home screen already reads.
- An extra endpoint `POST /api/grid` returns the default grid for the picked cars (latest qualifying order first), used by Race Setup.

## Not Covered by Automated Tests
- The page's look and keyboard handling in a real browser. These go into the manual checklist in Build and Test.

## PBT Compliance (partial mode)
| Rule | Status |
|---|---|
| PBT-02 | Compliant: garage and defaults files round-trip |
| PBT-03 | N/A for this unit: invariants live in Unit 1 |
| PBT-07 | Compliant: Unit 1 car generator reused |
| PBT-08 | Compliant: same Hypothesis profiles |
| PBT-09 | Compliant: Hypothesis |
