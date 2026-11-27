# Functional Design Plan: Unit 1 Race Engine

**Status: All answered on 2026-11-27 (Q1 C, Q2 A, Q3 A, Clarification 1 A).**

## Questions

## Question 1
About how long is one lap on your track for a fast lap? (This sets the default minimum lap time that stops one pass counting twice, and the simulator's lap times.)

A) Under 5 seconds

B) 5 to 10 seconds

C) 10 to 20 seconds

D) Over 20 seconds

E) Not sure yet (recommended if you haven't timed it: default minimum lap time of 2 seconds, which you can change in setup)

X) Other (please describe after [Answer]: tag below)

[Answer]: C (user: "I envision 10s-15s laps"; default minimum lap time 5 s)

## Question 2
A lap added by hand (+1 lap) gets the time of the button press, which is not the real crossing time. Should those laps count for fastest lap and qualifying ranking?

A) No: hand-added laps count for lap count and position, but their lap times are not used for best lap, fastest lap (purple) or qualifying ranking (recommended: a late button press can't steal pole or fastest lap)

B) Yes: treat them like any other lap

X) Other (please describe after [Answer]: tag below)

[Answer]: A (user: "follow your recommendation")

## Question 3
Once a session has ended and the results screen is showing, can laps still be corrected?

A) No: the session is final when it ends; correct laps before pressing End or before the last car finishes (recommended: simplest)

B) Yes: allow +1/-1 lap and DNF changes on the results screen, then re-save the file

X) Other (please describe after [Answer]: tag below)

[Answer]: A (user: "no")

## Clarification Question 1
**Problem found**: in requirements Question 4 you chose "cars line up behind the line; each crossing completes a lap", and in Clarification Question 4 you chose a jump start penalty for crossing the line before lights out. If the cars sit just behind the line, they cross it a moment after lights out, so that first crossing can't be a full lap. That option was worded wrongly on my side. How are the cars placed at the start?

A) Just behind the line, so they cross it right after lights out. That first crossing starts the race and is not a lap; lap 1 ends at the next crossing. Lap 1 time runs from lights out, as in F1. Jump starts can be detected (recommended: matches your jump start choice)

B) Just past the line, so the first crossing after lights out is the end of lap 1. Jump starts can't be detected by the camera, so the jump start penalty would be dropped

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Categories Evaluated Without Questions
- **Business logic modeling**: the engine keeps a log of events (start sequence, lights out, crossings, corrections, DNF, end) and recalculates the standings from it. A correction is just another event, so everything stays consistent.
- **Domain model**: from component-methods.md (Car, settings, CrossingEvent, snapshot, classification, result).
- **Business rules**: from FR-5 to FR-14 and US-7, US-10 to US-16. Remaining small rules (Final Lap in a 1-lap race, colors when a fastest lap is beaten, repeated jump-start crossings) follow F1 practice and are written into business-rules.md for your review.
- **Data flow and integration**: inputs are method calls with explicit times; outputs are snapshots, classification and the results file. No external systems.
- **Error handling**: invalid settings and unknown cars are rejected with a clear reason; events after the session ends are ignored.
- **Frontend**: not part of this unit.

## Execution Checklist
- [x] Confirm answers and resolve any ambiguity
- [x] Generate `aidlc-docs/construction/race-engine/functional-design/domain-entities.md`
- [x] Generate `aidlc-docs/construction/race-engine/functional-design/business-rules.md`
- [x] Generate `aidlc-docs/construction/race-engine/functional-design/business-logic-model.md`, including a Testable Properties section for property-based tests
- [x] Check every rule against FR-5 to FR-14 and the Unit 1 stories
