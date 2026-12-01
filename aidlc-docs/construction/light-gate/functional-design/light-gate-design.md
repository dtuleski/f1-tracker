# Light Gate: Requirements and Design

## Why
Colour mode (patches of a learned colour) was too imprecise live with the iPhone: the "car" was whichever
patch matched, it jumped between patches, learned sizes held only at one camera height, and the blurred
Red Bull often looked like the McLaren. On a 3-minute recording of 2026-12-01 colour mode found 1 of 11
Red Bull passes. The user approved a change of approach ("let's do it").

## Requirements
- **LG-01** Camera setting "Identify cars by" has a third choice, Light gate (whole car). AprilTag and Color stay.
- **LG-02** Each car is taught with a box around the whole car: its look is the colours of what differs from the empty track inside the box (colour shares in 27 classes), its size and its length along the driving direction. Looks are stored per car (`car_looks` in settings.json), separate from colour mode's learned colours.
- **LG-03** A car is everything near the line that differs from the empty track (Lab difference), dark parts included, within 1.1 car lengths each side of the line and between the line's ends.
- **LG-04** The crossing is timed when the car's nose (furthest point in the driving direction) reaches the line, interpolated between frames.
- **LG-05** When the nose has left the picture, it is carried on at the car's speed.
- **LG-06** A pass is over when its shape has been gone 0.3 s; only then is the crossing reported (with the time the nose was on the line).
- **LG-07** A shape longer than 1.6 car lengths is two cars nose to tail: front car = first car length behind the nose, second car's nose one car length back; each is named from its own part.
- **LG-08** Ignored: a pass longer than 2.5 s at the line (hands, a crash), and a shape that looks like neither car.
- **LG-09** After a clear pass, the car's look moves 10% towards what was seen (slow light changes, blur).
- **LG-10** Naming weighs each colour class by how much the learned cars differ in it, so colours all cars show (black, carpet smeared in by blur) don't drown the ones that tell them apart. A car must also be within 0.45 of its look overall, so colours no learned car has (a green box, hands) don't pass.
- **LG-11** A session with the camera in light gate mode needs every car taught, and no two cars that look alike (difference under 0.12).
- **LG-13** Cars touching side by side join into one wide shape. A shape wider than 1.6 learned car widths is cut where it is thinnest, if it narrows there to under 35% of its usual thickness, or if it is 1.75 to 2.6 car widths wide and its two halves look like two different learned cars; both parts must be car-sized. A single car seen wide (at an angle, smeared) stays whole. Learned looks now also store the car's width (older looks use 0.4 x length).
- **LG-12** The slow-motion video test can use the light gate; the clip's first frame is its empty track.

## Result on the recording (2026-12-01, 4320 frames, 24 fps)
Looks learned from one frame with both cars parked (box around each whole car).

| | Real crossings | Light gate | Colour mode |
|---|---|---|---|
| NOR | 10 | 10 | 10 |
| VER | 11 | 10 | 1 |
| Extra or wrong name | 0 | 0 | 1 |

The one miss is a nose-to-tail pair crossing 0.1 s apart while the line was near the top of the picture,
so the pair never showed its full length (LG-07 needs both cars in view). About 8 ms per frame including
video decoding.

## First live feedback (2026-12-01)
Both cars parked apart at the line: each named correctly. Parked touching side by side: one shape, named
once (NOR) between the cars, which led to LG-13. A first version without the narrow-gap check split single
cars seen wide and made 2 false crossings on the recording; with it the recording is back to 20 of 21 and
no extra. Cars pressed together (wheels touching, no clear gap) still merged; the two-different-halves rule fixed that. The status line showed "AprilTag" in light gate mode (display only); fixed.

## Limits
- Needs a fresh empty track when the light or the camera changes.
- Put the line across the middle of the picture so a car is fully in view on both sides of it.
- Two cars nose to tail may be counted as one if they don't fit in the picture together.
