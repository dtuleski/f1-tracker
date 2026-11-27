# NFR Requirements Plan: Unit 1 Race Engine (tech stack for the whole app)

**Status: Answered on 2026-11-27 (Q1 A, Q2 A default, Q3 B default, Q4 A).** The tech stack chosen here is used by all three units.

What I checked on your MacBook: macOS on Apple Silicon (arm64), Python 3.11.3, Homebrew and Node 20 are installed.

## Questions

## Question 1
Which technology should the app be built with?

A) Python for the program (camera, AprilTags, race engine, local server) with a plain web page for the screens. Python has the best camera and AprilTag support (OpenCV), and 3.11 is already on your Mac (recommended)

B) Node.js / TypeScript for everything (camera and AprilTag support is weaker)

X) Other (please describe after [Answer]: tag below)

[Answer]: A (user: "use recommended")

## Question 2
Do you plan to read or change the code yourself?

A) No, or only small tweaks: keep the code and setup as simple as possible

B) Yes, and I know Python

C) Yes, and I know JavaScript/TypeScript better

X) Other (please describe after [Answer]: tag below)

[Answer]: A (default applied; user replied "use recommended" and this question had no recommended option)

## Question 3
How far from the MacBook will you and your son be while driving? (Sets the text size of the timing screen.)

A) About 1-2 m

B) About 2-4 m

C) More than 4 m

X) Other (please describe after [Answer]: tag below)

[Answer]: B (default applied; user replied "use recommended" and this question had no recommended option)

## Question 4
If the app or the MacBook crashes in the middle of a race, what should happen?

A) The app writes the race log to disk as it goes; after a restart, the interrupted race's laps can be recovered into a results file (recommended: cheap to do, nothing lost)

B) Nothing special: results are only saved when a session ends

X) Other (please describe after [Answer]: tag below)

[Answer]: A (user: "use recommended")

## Categories Evaluated Without Questions
- **Scalability**: N/A. One session at a time, up to 4 cars, one MacBook.
- **Performance**: set by requirements: snapshot recalculation well under the 0.2 s UI update target; engine work per crossing a few milliseconds at most.
- **Availability**: N/A beyond Question 4. Local app, used on race days only.
- **Security**: security extension is off. Baseline kept: server listens only on the MacBook (127.0.0.1), no accounts, no internet needed.
- **Maintainability**: race engine separate from camera and UI; tests for every story; property-based tests in partial mode with a chosen framework (PBT-09).
- **Usability**: covered by Question 3 and the personas.

## Execution Checklist
- [x] Confirm answers and resolve any ambiguity
- [x] Generate `aidlc-docs/construction/race-engine/nfr-requirements/nfr-requirements.md`
- [x] Generate `aidlc-docs/construction/race-engine/nfr-requirements/tech-stack-decisions.md`, including the property-based testing framework (PBT-09)
- [x] Check the choices against camera, AprilTag, browser UI and testing needs of all three units
