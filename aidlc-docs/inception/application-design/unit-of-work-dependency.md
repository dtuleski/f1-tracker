# Unit of Work Dependencies

## Dependency Matrix

Rows depend on columns.

| Unit | Unit 1 Race Engine | Unit 2 App, UI and Simulation | Unit 3 Camera and Tags |
|---|---|---|---|
| Unit 1 Race Engine | | No | No |
| Unit 2 App, UI and Simulation | Yes: engine, start sequence, clock, results store, shared types | | No (camera is optional; app runs in simulation without it) |
| Unit 3 Camera and Tags | Yes: shared types (CrossingEvent, CameraSettings), Clock | Yes: plugs into Session Service as a crossing source; adds Camera Setup screen and tag sheet page to the server and UI; reads cars and camera settings from Setup Store | |

## Build Order
1. **Unit 1** first: no dependencies.
2. **Unit 2** next: needs Unit 1.
3. **Unit 3** last: needs Units 1 and 2.

There is no parallel work; one unit at a time.

## Integration Points

| Point | Between | Contract |
|---|---|---|
| Engine calls | Unit 2 to Unit 1 | Race Engine methods from component-methods.md, with explicit times |
| Results files | Unit 2 to Unit 1 | Results Store `save` and `load` |
| Crossing source | Unit 3 to Unit 2 | Crossing Source interface: `start(on_crossing)`, `stop()`, `status()`; events are CrossingEvent(tag_id, time, source) |
| Time base | Units 2 and 3 to Unit 1 | Clock `now()`; camera frame times converted to this base |
| Camera settings | Unit 3 to Unit 2 | Setup Store `get_camera_settings` and `save_camera_settings` |
| UI pages | Unit 3 to Unit 2 | Camera Setup and tag sheet pages added to the existing web server and navigation |

## Integration Checkpoints
- **After Unit 2**: full qualifying and race in simulation mode, results file saved and readable.
- **After Unit 3**: the same session run with the camera source selected; switching between camera and simulation needs no other change.
