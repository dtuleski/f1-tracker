# Application Design Plan

**Status: Answered (Q1 A, Q2 A, Q3 A) on 2026-11-27.**

## Questions

## Question 1
During a race, where do the controls go (start button, +1/-1 lap, DNF, end race)?

A) One full-screen timing screen with a slim control strip and keyboard shortcuts (recommended: one MacBook screen, controls always at hand)

B) Two separate browser windows: a control window and a timing tower window (only useful with a second display)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 2
Where should saved result files and settings (cars, camera line) live?

A) A `data` folder inside the app folder (recommended: everything in one place, easy to back up or delete)

B) A folder in my Documents, for example `Documents/F1 Tracker`

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 3
How should the camera and the simulator feed the race engine?

A) Both produce the same "car X crossed the line at time T" events, and the race engine only sees those events. Camera processing runs inside the same program, started by the one command (recommended: simulation and camera are swappable, the engine is easy to test)

B) The camera runs as a separate program that sends events to the main app (more moving parts, only useful if the camera ever moves to another computer)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Execution Checklist
- [x] Confirm answers and resolve any ambiguity
- [x] Generate `aidlc-docs/inception/application-design/components.md` with component definitions and high-level responsibilities
- [x] Generate `aidlc-docs/inception/application-design/component-methods.md` with method signatures (business rules detailed later in Functional Design)
- [x] Generate `aidlc-docs/inception/application-design/services.md` with service definitions and orchestration
- [x] Generate `aidlc-docs/inception/application-design/component-dependency.md` with dependency matrix, communication patterns and data flow
- [x] Generate `aidlc-docs/inception/application-design/application-design.md` consolidating the above
- [x] Validate design completeness against FR-1 to FR-16 and US-1 to US-17
