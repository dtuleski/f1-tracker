# Unit of Work Plan

**Status: Answered (Q1 A, Q2 A) on 2026-11-27. Plan approved; artifacts generated.**

## Question 1
How should the build be split into units?

A) Three units, built in this order: (1) Race Engine, (2) App, UI and Simulation, (3) Camera and Tags. After unit 2 the full app works in simulation mode; unit 3 adds the camera (recommended: you can race with the keyboard simulator before the camera arrives)

B) Two units: (1) Race Engine with App, UI and Simulation together, (2) Camera and Tags

C) One unit: build everything at once

X) Other (please describe after [Answer]: tag below)

[Answer]: A (user: "use recommended")

## Question 2
How should the code be organized?

A) One program with one folder per unit: `src/race_engine/`, `src/app/`, `src/camera/`, and tests in `tests/race_engine/`, `tests/app/`, `tests/camera/` (recommended: clear boundaries, still one start command)

B) One flat `src/` folder with all files together

X) Other (please describe after [Answer]: tag below)

[Answer]: A (user: "use recommended")

## Categories Evaluated Without Questions
- **Team alignment**: N/A. One developer (you, with AI help); no ownership boundaries.
- **Technical considerations (scaling, deployment)**: N/A. All units run in one program on the MacBook.
- **Dependencies and communication**: already decided in Application Design (Q3 A): units talk through direct calls and crossing events inside one program.
- **Business domain**: the units follow the natural domain split: race rules, race-day app, camera detection.

## Execution Checklist
- [x] Confirm answers and resolve any ambiguity
- [x] Generate `aidlc-docs/inception/application-design/unit-of-work.md` with unit definitions, responsibilities and code organization
- [x] Generate `aidlc-docs/inception/application-design/unit-of-work-dependency.md` with dependency matrix
- [x] Generate `aidlc-docs/inception/application-design/unit-of-work-story-map.md` mapping every story to a unit
- [x] Validate unit boundaries and dependencies against the application design
- [x] Ensure all stories US-1 to US-17 are assigned to units
