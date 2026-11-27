# Component Dependencies

## Dependency Matrix

Rows depend on columns ("X" means the row uses the column).

| Component | C1 Engine | C2 Start Seq | C3a Camera | C3b Sim | C4 Clock | C5 Session | C6 Setup | C7 Results | C8 Tag Sheet | C9 Server |
|---|---|---|---|---|---|---|---|---|---|---|
| C1 Race Engine | | | | | | | | | | |
| C2 Start Sequence | | | | | X | | | | | |
| C3a Camera Source | | | | | X | | X | | | |
| C3b Simulator Source | | | | | X | | | | | |
| C4 Clock | | | | | | | | | | |
| C5 Session Service | X | X | X | X | X | | X | X | | |
| C6 Setup Store | | | | | | | | | | |
| C7 Results Store | | | | | | | | | | |
| C8 Tag Sheet | | | | | | | | | | |
| C9 Web Server | | | X | X | | X | X | X | X | |
| C10 Browser UI | | | | | | | | | | X |

Key points:
- **The Race Engine depends on nothing.** It can be tested on its own and driven by the simulator, the camera or tests in the same way.
- **The Browser UI talks only to the Web Server.**
- **Camera and Simulator are interchangeable** behind the Crossing Source interface.

## Communication Patterns

| From | To | Pattern |
|---|---|---|
| Browser UI | Web Server | Request/response for setup and control actions |
| Web Server | Browser UI | Push channel for live snapshots; image stream for camera preview |
| Crossing Source | Session Service | Event callback: CrossingEvent(tag_id, time, source) |
| Start Sequence | Session Service | Event callbacks: light step, lights out |
| Session Service | Race Engine | Direct method calls with explicit times |
| Session Service | Results Store, Setup Store | Direct calls; files in `data/` |

## Data Flow: a Lap During a Race

```mermaid
flowchart LR
    CAM["Camera Capture"] --> DET["Tag Detector"]
    DET --> LCD["Line Crossing Detector"]
    SIM["Simulator Source"] --> SES["Session Service"]
    LCD --> SES
    SES --> ENG["Race Engine"]
    ENG --> SES
    SES --> SRV["Web Server"]
    SRV --> UI["Browser UI"]
    UI --> SRV
    SES --> RES["Results Store"]
```

### Text Alternative
```
Camera Capture -> Tag Detector -> Line Crossing Detector --+
                                                           |
Simulator Source ------------------------------------------+--> Session Service
                                                                  |      ^
                                                                  v      |
                                                              Race Engine
Session Service -> Web Server -> Browser UI (snapshot pushed)
Browser UI -> Web Server -> Session Service (start, +1/-1 lap, DNF, end)
Session Service -> Results Store (when the session ends)
```

## Data Flow: Race Start
```
1. UI "Start" -> Web Server -> Session Service
2. Session Service -> Race Engine.start_sequence_began(t0)
3. Session Service -> Start Sequence.start()
4. Start Sequence -> light 1..5 (one per second) -> Session Service -> snapshot to UI
5. Start Sequence -> lights out (t1) -> Session Service -> Race Engine.lights_out(t1)
6. Crossings between t0 and t1 -> Race Engine flags jump start
```
