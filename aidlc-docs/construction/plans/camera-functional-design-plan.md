# Functional Design Plan: Unit 3 Camera and Tags

**Status: Run under the user's blanket approval ("approve them all", 2026-11-27).** The questions below were answered with the recommended option on the user's behalf. Each can be changed later.

## Questions (answered with defaults)

## Question 1
Which AprilTag family?

A) tag25h9: 35 tags (IDs 0 to 34), 7x7 cells including the black border, strong error checking. Good balance for tiny tags (recommended)

B) tag16h5: 30 tags, bigger cells (6x6) but more false detections

C) tag36h11: 587 tags, smaller cells (8x8), harder to read when tiny

X) Other

[Answer]: A (default)

## Question 2
How big should the printed tag be?

A) 15 mm black square, with a white border of one cell around it (card about 20 mm). The sheet lets you pick 10 to 25 mm (recommended starting size; confirm in the camera test)

X) Other

[Answer]: A (default)

## Question 3
How is the start/finish line set?

A) Click two points on the live camera image, then pick which way the cars drive across it with an arrow button (recommended)

X) Other

[Answer]: A (default)

## Question 4
What should the camera setup screen show to help tuning?

A) Live image with tags outlined and the line drawn, measured frame rate, processing time per frame, which registered cars were seen in the last 3 seconds, unknown tags, and how many frames each tag was seen in during its last pass (recommended)

X) Other

[Answer]: A (default)

## Question 5
How should exposure (motion blur) be handled?

A) No exposure control in the app. The camera check tool and the setup screen show whether tags are read during a pass; the Build and Test checklist covers lighting. Exposure control is added later only if the real camera needs it and macOS allows it (recommended: macOS often ignores exposure settings for USB cameras)

X) Other

[Answer]: A (default)

## Execution Checklist
- [x] Confirm answers and resolve any ambiguity
- [x] Generate `aidlc-docs/construction/camera/functional-design/domain-entities.md`
- [x] Generate `aidlc-docs/construction/camera/functional-design/business-rules.md`
- [x] Generate `aidlc-docs/construction/camera/functional-design/business-logic-model.md` with Testable Properties
- [x] Generate `aidlc-docs/construction/camera/functional-design/frontend-components.md` (Camera Setup screen, tag sheet, source switch)
