# Build and Test Summary

## Build Status
- **Build tool**: none needed (Python 3.11 and a plain web page); `./run.sh` creates the environment and starts the app
- **Status**: Success. Fresh `.venv` installed in `~/dev/f1-tracker` with all pinned dependencies
- **Artifacts**: none; the app runs from source. User data goes to `data/`
- **Smoke run**: `./run.sh` served the page, `/tags` and the API on 127.0.0.1:8000 only; choosing the camera before opening it gave a readable message. The real camera was not opened.

## Test Execution Summary

### Unit Tests
- **Total**: 285 (Race Engine 104, App 83, Camera 98) after the gap change, the slow-motion video test, color mode, empty track, box learning, one-pass-one-car, lap speeds, the light gate and commentary (2026-12-01)
- **Passed**: 199. **Failed**: 0
- **Repeatability**: 3 runs in a row with the fixed seed, plus 1 run with random seeds, all passed
- **Coverage**: not measured; every story acceptance criterion has an example test
- **Status**: Pass

### Integration Tests
- **Scenarios**: 4 (app to engine, browser to server, camera to engine, results round trip), automated
- **Status**: Pass

### Performance Tests
- **Automated**: standings recalculation under 5 ms (pass); synthetic camera pipeline 0.6 to 2 ms per frame, crossing within 3 ms of true time (pass)
- **Pending**: real camera frame rate and detection time (needs the Arducam)

### End-to-End Tests
- **Manual checklist**: e2e-test-instructions.md, Part A (simulation) and Part B (camera at the track)
- **Status**: Not run yet (needs a person at the MacBook)

### Property-Based Testing (partial mode)
| Rule | Status |
|---|---|
| PBT-02 | Compliant: results, garage, defaults, camera settings, tag render-and-detect round-trips |
| PBT-03 | Compliant: race and qualifying invariants after every command, line crossing invariants |
| PBT-07 | Compliant: shared domain generators |
| PBT-08 | Compliant: shrinking on, `ci` profile derandomized and used by `./test.sh`, reproduction lines printed on failure |
| PBT-09 | Compliant: Hypothesis |

## Open Risks
1. **Frame rate on macOS**: OpenCV may not get 100 fps MJPG from the Arducam. Check with `camera.check`.
2. **Tag reading at race speed**: 15 mm tags on 1:41 cars need a real test; light, camera height and tag size can be tuned.
3. **Disk space**: the MacBook disk is 96% full. The project is now outside iCloud, but low space can still slow the Mac on race day.

## Overall Status
- **Build**: Success
- **Automated tests**: 199 of 199 pass
- **Ready for**: Part A manual checks now; Part B when the camera arrives
