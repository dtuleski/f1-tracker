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
| Colors | Built-in ranges per team, from the cars' own paint, no stickers |
| Setting | A toggle AprilTag / Color, keeping the selected camera, so tags can still be tested on the Arducam |

## Requirements
- **CC-01** Camera setting "Identify cars by": AprilTag (default) or Color. Saved with the camera settings.
- **CC-02** Changing it keeps the selected camera, the line, the direction and the search margin.
- **CC-03** In Color mode the live camera finds cars by color in the search box; everything after that (line crossing, sessions, laps) is unchanged.
- **CC-04** Built-in colors: McLaren papaya; Red Bull red (its navy is almost black on camera).
- **CC-05** Frames are scaled to 960 px wide before the color search, so the thresholds don't depend on the camera's resolution.
- **CC-06** A blob whose colors are too mixed to name is skipped for that frame.
- **CC-07** In Color mode only blobs between the two ends of the line count (a window beside the track reflected the McLaren; without this the reflection was counted as a Red Bull).
- **CC-08** In Color mode with the camera as source, a session can't be set up with a car whose team has no built-in color, or with two cars of the same team. The message says why.
- **CC-09** The mode can't be changed while a session is set up or running.
- **CC-10** The slow-motion video test uses the same setting (and can switch it); in Color mode tag size and speed are not shown.
- **CC-11** A black-and-white camera in Color mode shows a message instead of finding nothing silently.
- **CC-12** The preview in Color mode is in color, with a green circle on each car found.

## Rules
| Rule | Value | Where it comes from |
|---|---|---|
| Papaya (McLaren) | H 5-20, S 150-255, V 120-255 | McLaren paint; carpet shadows share the hue but have S about 100, V under 61 |
| Red (Red Bull) | H 165-180 or 0-3, S 100-255, V 90-255 | Red Bull wings and stripes |
| Name a blob | papaya share at least 0.7, or red share at least 0.4 (of papaya + red pixels) | The Red Bull also has orange and yellow parts |
| Join parts of a car | dilate 31 px at 960 wide | 15 and 25 px split the McLaren nose off as a red "car"; 31 found all 10 passes with no extra |
| Smallest car | blob 800 px, 150 colored px, at 960 wide | |
| Position | centre of the blob (the colored parts of the car) | Crossing is about 0.2-0.5 s after the nose; the same for every lap of a car |

Each car found is reported as a detection with that car's tag ID, so `LineCrossingDetector` and the
session code need no change. With two cars of one team in the Garage, both get the detection; CC-08
makes sure only one of them is in the session.

## Result on IMG_3374
| Method | Laps counted | Extra (false) |
|---|---|---|
| AprilTag | 5 | 0 |
| Color (final rules) | 10 | 0 |

## Not tested yet
Live iPhone at 24 fps (blur about 12 cm per frame at 3 m/s), other rooms and lighting.
