# Identify Cars by Color: Requirements and Design

## Why
With the iPhone as camera, AprilTags blur at RC speed. On the slow-motion clip IMG_3374 (240 fps,
2026-11-29) tags gave 5 laps; the cars' paint gave 10, including 5 fast passes where the tag could not
be read. Color keeps working when the image is blurred.

## Decisions (user, 2026-11-29)
| Question | Answer |
|---|---|
| Cars | Only VER (Red Bull) and NOR (McLaren) |
| Camera | The iPhone (the Arducam OV9281 is black-and-white, so it can only use tags) |
| Colors | First built-in ranges per team; after the first live race, learned per car (approved "yes") |
| Setting | A toggle AprilTag / Color, keeping the selected camera, so tags can still be tested on the Arducam |

## Change after the first live race (2026-11-29)
Built-in ranges from the slow-motion clip failed in the live iPhone feed: the camera's color balance
differs, the McLaren's orange moved from H 5-20 to H 1-10, and the blurred Red Bull livery fell inside
it. The Red Bull's red wing and its orange body became two cars, so every Red Bull pass also counted a
McLaren pass 0.1 s later, and a red spot by the wall counted as a Red Bull. A recording with one car at
a time (/tmp/rec/live.mp4, 4496 frames) showed this. The user approved learning each car's colors.

## Requirements
- **CC-01** Camera setting "Identify cars by": AprilTag (default) or Color. Saved with the camera settings.
- **CC-02** Changing it keeps the selected camera, the line, the direction and the search margin.
- **CC-03** In Color mode the live camera finds cars by color in the search box; everything after that (line crossing, sessions, laps) is unchanged.
- **CC-05** Frames are scaled to 960 px wide first, so sizes don't depend on the camera's resolution.
- **CC-06** A group of colors that matches no learned car well enough is ignored.
- **CC-07** Only cars between the two ends of the line count (reflections in a window or on a rail beside the track).
- **CC-08** In Color mode with the camera as source, a session can't be set up with a car whose colors weren't taught, or with two cars that look alike. The message says why.
- **CC-09** The mode can't be changed, and colors can't be taught, while a session is set up or running.
- **CC-10** The slow-motion video test uses the same setting and the learned colors; in Color mode tag size and speed are not shown.
- **CC-11** A black-and-white camera in Color mode shows a message.
- **CC-12** The preview in Color mode is in color, with a green circle on each car found.
- **CC-13** Camera setup, Car colors: "Learn <code>" for each car takes the latest frame and stores that car's colors (hue profile, colored pixels, length) as the camera sees them now. The car must be alone on the line.
- **CC-14** Colored parts closer than 0.4 car lengths are one car, so one car is never reported as two.
- **CC-15** A group smaller than 0.2 of the learned car is ignored (spots, reflections).
- **CC-16** Car colors shows which cars look alike to the camera. Deleting a car deletes its colors.
- **CC-17** "Empty track" (Camera setup, Car colors) stores the whole picture with no cars, at 960 px wide (`data/empty-track.png`). From then on only colored pixels that differ from it count, in timing and in learning. Taken again whenever the light or the camera changes; a picture of another size is ignored with a message.
- **CC-19** One pass, one car: when two different cars cross within 0.3 s and within 8% of the line's length of each other, they are one car named twice; the name read in more frames of the pass is kept (a tie keeps the first). Crossings are held 0.3 s for this; their times are unchanged.
- **CC-18** Learning a car: press Learn for it, then drag a box around the car on the preview. The car's colors are the colored pixels inside the box that differ from the empty track. Learning needs the empty track first.

## Rules
| Rule | Value | Why |
|---|---|---|
| Colored pixel | S at least 90, V at least 70 | Carpet, shadows and the navy fall below; an empty track has about 15 such pixels |
| Hue profile | 30 bins of 6 hue steps, shares summing to 1 | |
| Learning | colored pixels inside the drawn box that differ from the empty track, at least 300 | the first version took the largest colored piece between the line ends and learned a warm-lit carpet patch as VER (2026-11-30) |
| Differs from the empty track | hue moved more than 8, or saturation more than 45, or brightness more than 60 | a warm lamp tints the carpet but keeps its hue and saturation; a car changes at least one |
| Car length | the longer side of the colored pixels' 2-98% spread | |
| One car | parts within 0.4 x the shortest learned car length | 0.5 merged NOR and VER nose to tail on the slow-motion clip |
| Match | histogram intersection at least 0.5 with the best profile | |
| Size | at least 0.2 x the learned colored pixels | blur and the frame edge lose pixels; real cars were at least 0.22 (5th percentile) |
| Alike | profiles more than 0.7 similar can't race together | NOR and VER learned live: 0.3 |
| Position | centre of the car's colored pixels | crossing a little after the nose; the same for every lap of a car |

Each car found is reported as a detection with that car's tag ID, so `LineCrossingDetector` and the
session code need no change.

## Results
| Recording | Method | Counted | Extra (false) |
|---|---|---|---|
| IMG_3374, slow motion, 240 fps | AprilTag | 5 | 0 |
| IMG_3374 | Built-in ranges (first version) | 10 | 0 |
| IMG_3374 | Learned colors | 10 of 10 | 0 |
| Live iPhone, 30 fps, one car at a time | Built-in ranges | 6 VER, 5 NOR | 7 NOR copies of VER, plus VER at the wall |
| Live iPhone | Learned colors | 6 VER, 5 NOR | 0 |

## Change after the evening session (2026-11-30)
A warm lamp at the finish line tinted the carpet orange-beige: about 49,000 pixels of carpet passed the
"colored" test, a car in the light mixed with it, and one car's passes were named NOR and VER in turn.
Teaching VER again in that light learned the carpet, because learning took the largest colored piece.
The user asked for the empty track and for drawing a box around the car (CC-17, CC-18).

## Rear wing only (2026-11-30, user's test)
I advised boxing the whole car. The user boxed only the rear wings, which differ most (papaya on the
McLaren, navy with red on the Red Bull), and got about 95% right. Likely reasons: the blurred Red Bull
body turns orange like the McLaren, so leaving it out of the profiles keeps them apart; and the shorter
learned length keeps the grouping distance small. Remaining error: while VER stood still and NOR drove,
one NOR pass also produced a VER crossing 0.03 s earlier (51.33 VER, 51.36 NOR), which started VER's
first timed lap, so VER's real first crossing 17.6 s later showed a 17-second lap. CC-19 removes such
doubles. Replaying the 19:33 recording with the wing profiles, CC-19 dropped both NOR copies of VER passes.

## Limits
- Take the empty track and teach again when the light changes a lot (day to evening, lamps on or off) or the camera moves.
- The iPhone changes its exposure by itself; if a big change makes the carpet look different from the empty track, take it again.
- Two cars nose to tail closer than about 0.4 car lengths merge into one for those frames.
- End the line at the track edges, not on a rail or wall that reflects the cars.
