# Execution Plan

## Detailed Analysis Summary

### Change Impact Assessment
- **User-facing changes**: Yes. Every screen is new: setup, camera setup, tag sheet, qualifying, race timing tower, results.
- **Structural changes**: Yes. New app with these parts: camera and tag detection, race and timing logic, simulator, local web server, browser UI, results files.
- **Data model changes**: Yes. New data for cars, session settings, crossings, laps, penalties, classification, and saved result files.
- **API changes**: Yes. New internal interface between the local server and the browser UI (live updates and setup actions).
- **NFR impact**: Yes. Timing precision depends on camera frame timestamps; UI must update within about 0.2 s; runs offline and local only.

### Risk Assessment
- **Risk Level**: Medium. The race rules are well defined; the unknowns are the camera's real frame rate on macOS and tag readability on 1:41 cars.
- **Rollback Complexity**: Easy. New project with no existing users or data.
- **Testing Complexity**: Moderate. Race logic is testable without hardware; camera detection needs a real test at the track.

### Recommended Build Order (proposed units, confirmed in Units Generation)
1. **Race engine**: race and qualifying rules, timing, positions, gaps, penalties, corrections, results files. Pure logic, no camera or UI.
2. **App and UI with simulation**: local server, browser screens, F1 start lights, timing tower, setup screens, simulation mode. Fully usable before the camera arrives.
3. **Camera and tags**: camera capture, AprilTag detection, line crossing, camera setup screen, printable tag sheet.

## Workflow Visualization

```mermaid
flowchart TD
    Start(["User Request"])
    subgraph INCEPTION["INCEPTION PHASE"]
        WD["Workspace Detection<br/><b>COMPLETED</b>"]
        RE["Reverse Engineering<br/><b>SKIP</b>"]
        RA["Requirements Analysis<br/><b>COMPLETED</b>"]
        US["User Stories<br/><b>COMPLETED</b>"]
        WP["Workflow Planning<br/><b>COMPLETED</b>"]
        AD["Application Design<br/><b>EXECUTE</b>"]
        UG["Units Generation<br/><b>EXECUTE</b>"]
    end
    subgraph CONSTRUCTION["CONSTRUCTION PHASE"]
        FD["Functional Design<br/><b>EXECUTE</b>"]
        NFRA["NFR Requirements<br/><b>EXECUTE</b>"]
        NFRD["NFR Design<br/><b>SKIP</b>"]
        ID["Infrastructure Design<br/><b>SKIP</b>"]
        CG["Code Generation<br/><b>EXECUTE</b>"]
        BT["Build and Test<br/><b>EXECUTE</b>"]
    end
    subgraph OPERATIONS["OPERATIONS PHASE"]
        OPS["Operations<br/><b>PLACEHOLDER</b>"]
    end
    Start --> WD
    WD --> RA
    RA --> US
    US --> WP
    WP --> AD
    AD --> UG
    UG --> FD
    FD --> NFRA
    NFRA --> CG
    CG -.->|Next unit| FD
    CG --> BT
    BT -.-> OPS
    BT --> End(["Complete"])

    style WD fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style RA fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style US fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style WP fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style CG fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style BT fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style AD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style UG fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style FD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style NFRA fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style RE fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style NFRD fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style ID fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style OPS fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style Start fill:#CE93D8,stroke:#6A1B9A,stroke-width:3px,color:#000
    style End fill:#CE93D8,stroke:#6A1B9A,stroke-width:3px,color:#000
    style INCEPTION fill:#BBDEFB,stroke:#1565C0,stroke-width:3px,color:#000
    style CONSTRUCTION fill:#C8E6C9,stroke:#2E7D32,stroke-width:3px,color:#000
    style OPERATIONS fill:#FFF59D,stroke:#F57F17,stroke-width:3px,color:#000
    linkStyle default stroke:#333,stroke-width:2px
```

### Text Alternative
```
INCEPTION PHASE
- Workspace Detection ........ COMPLETED
- Reverse Engineering ........ SKIP (greenfield)
- Requirements Analysis ...... COMPLETED
- User Stories ............... COMPLETED
- Workflow Planning .......... COMPLETED
- Application Design ......... EXECUTE
- Units Generation ........... EXECUTE

CONSTRUCTION PHASE (per unit)
- Functional Design .......... EXECUTE (race engine, camera and tags)
- NFR Requirements ........... EXECUTE (once, first unit; tech stack)
- NFR Design ................. SKIP
- Infrastructure Design ...... SKIP
- Code Generation ............ EXECUTE (every unit)
- Build and Test ............. EXECUTE (after all units)

OPERATIONS PHASE
- Operations ................. PLACEHOLDER
```

## Phases to Execute

### INCEPTION PHASE
- [x] Workspace Detection (COMPLETED)
- [x] Reverse Engineering (SKIPPED: greenfield, no existing code)
- [x] Requirements Analysis (COMPLETED)
- [x] User Stories (COMPLETED)
- [x] Execution Plan (COMPLETED, awaiting approval)
- [ ] Application Design - EXECUTE
  - **Rationale**: Six new components (camera and tags, race engine, simulator, server, UI, results files). Their boundaries matter: the race engine must not depend on the camera or UI, so simulation and tests can drive it.
- [ ] Units Generation - EXECUTE
  - **Rationale**: Splitting the work into three units lets the app be built and used in simulation mode before the camera arrives, and keeps each code generation step a reviewable size.

### CONSTRUCTION PHASE
- [ ] Functional Design - EXECUTE (race engine and camera units; skip for the UI unit)
  - **Rationale**: The race engine holds most of the rules (lap 1 from lights out, jump start, chequered flag, lapped cars, qualifying at zero, corrections, tie-breaks). The camera unit holds line-crossing and repeat-detection rules. Both need exact rules written down before code. This is also where the testable properties for the partial property-based testing mode are listed.
- [ ] NFR Requirements - EXECUTE (once, minimal)
  - **Rationale**: The tech stack still has to be chosen: language, camera and AprilTag libraries, web server, live update method, and the property-based testing framework (required by rule PBT-09). Timing precision and UI update speed also need concrete targets.
- [ ] NFR Design - SKIP
  - **Rationale**: Local, single-user app. No scaling, security or availability patterns needed beyond what NFR Requirements and Functional Design set.
- [ ] Infrastructure Design - SKIP
  - **Rationale**: Runs only on the MacBook. No cloud, servers or deployment.
- [ ] Code Generation - EXECUTE (ALWAYS, per unit)
  - **Rationale**: Implementation planning and code for each unit.
- [ ] Build and Test - EXECUTE (ALWAYS)
  - **Rationale**: Build and run all tests, plus a checklist for the first real-camera test at the track.

### OPERATIONS PHASE
- [ ] Operations - PLACEHOLDER
  - **Rationale**: Future deployment and monitoring workflows

## Estimated Timeline
- **Remaining stages**: Application Design, Units Generation, Functional Design (2 units), NFR Requirements, Code Generation (3 units), Build and Test
- **Estimated duration**: a few working sessions. Each stage ends with a review by you, so the pace depends mostly on review turnaround.

## Success Criteria
- **Primary goal**: Run a full qualifying session and race with F1-style timing on the MacBook, first in simulation mode, then with the camera.
- **Key deliverables**:
  - Working app started with one command
  - Race engine with example-based and property-based tests
  - Simulation mode
  - Camera setup screen and printable tag sheet
  - Build, test and first-camera-test instructions
- **Quality gates**:
  - All acceptance criteria in stories.md pass in simulation mode
  - Property-based tests (partial mode: PBT-02, PBT-03, PBT-07, PBT-08, PBT-09) pass with seeds logged
  - Camera test at the track: frame rate measured and every car's tag detected at race speed
