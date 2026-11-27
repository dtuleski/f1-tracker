# Unit Test Execution

## Run
```bash
./test.sh                                  # everything (ci profile: fixed seed)
./test.sh tests/race_engine                # one unit
HYPOTHESIS_PROFILE=dev ./test.sh           # random seeds, 500 examples per property
./test.sh tests/camera --hypothesis-show-statistics
```

## Expected Results

| Unit | Tests | Example-based files | Property-based files |
|---|---|---|---|
| Race Engine | 104 | `test_*_examples.py` (race, qualifying, validation, start lights, formatting, results and recovery), `test_performance.py` | `test_engine_properties.py` (TP-02 to TP-12, TP-14), `test_start_sequence_properties.py` (TP-13), `test_results_store_properties.py` (TP-01) |
| App | 50 | setup store, simulator, session service, snapshot view, server, camera API | `test_setup_store_properties.py` |
| Camera | 45 | geometry, line crossing, detector, camera source, tag sheet | `test_line_crossing_properties.py` (TP-C1 to TP-C4), `test_detector_properties.py` (TP-C5, TP-C6) |
| **Total** | **199** | | |

- Expected: 199 passed, 0 failed, about 10 seconds (`ci`), about 22 seconds (`dev`).
- No camera is needed: camera tests use synthetic frames with rendered tags.
- Coverage is not measured (no coverage tool installed, to keep dependencies small). Every acceptance criterion in stories.md has an example test.

## Property-Based Tests (PBT-08)
- Shrinking is on. A failure prints the smallest failing example and a `@reproduce_failure('6.170.22', b'...')` line; paste it above the test to replay the exact case.
- `./test.sh` uses the `ci` profile (`derandomize=True`), so runs are repeatable. There is no CI service; `./test.sh` is the pipeline and always runs the property tests.
- When a property finds a bug, add the shrunk case as an example test (PBT-10).

## If Tests Fail
1. Read the failing test name and the assertion message.
2. Rerun just that test: `./test.sh tests/race_engine/test_race_examples.py::test_worked_example -q`.
3. Fix the code, rerun the whole suite.
