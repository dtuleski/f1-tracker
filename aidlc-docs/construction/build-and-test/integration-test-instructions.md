# Integration Test Instructions

The three units run in one program. Their interactions are covered by automated tests that run with `./test.sh`, plus one manual check with the real camera (see e2e-test-instructions.md).

## Automated Scenarios

### Scenario 1: App to Race Engine (session from setup to results file)
- **Tests**: `tests/app/test_session_service_examples.py::test_full_race_in_simulation`, `test_qualifying_sets_default_grid`, `test_interrupted_session_can_be_recovered`
- **Covers**: setup validated by the engine, start lights timer, crossings, Final Lap, chequered flag, results file saved, qualifying order becomes the default grid, session log written before each update, crash recovery.

### Scenario 2: Browser to Server to Session (API and live updates)
- **Tests**: `tests/app/test_server_examples.py::test_race_over_the_api_with_live_updates`, `test_qualifying_and_default_grid`
- **Covers**: REST actions, WebSocket snapshot on connect and after each crossing, reconnect after a browser refresh, readable errors.

### Scenario 3: Camera to App to Race Engine
- **Tests**: `tests/app/test_camera_api_examples.py::test_source_switching_rules_and_crossing_handoff`, `tests/camera/test_camera_source_examples.py::test_tag_crossing_through_full_pipeline`
- **Covers**: synthetic frames, tag detection, line crossing with interpolated time, crossing handed from the camera thread to the server's event loop, lap counted by the engine; source switching refused during a session; falling back to simulation when the camera is closed.

### Scenario 4: Results file round trip
- **Tests**: `tests/race_engine/test_results_store_properties.py`
- **Covers**: any finished race or qualifying session reads back exactly.

## Run
```bash
./test.sh tests/app tests/camera
```
- **Expected**: all pass. No services to start, nothing to clean up (tests use temporary folders).
