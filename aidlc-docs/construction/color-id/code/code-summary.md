# Code Summary: Identify Cars by Color

| File | What it does |
|---|---|
| `src/camera/color_id.py` | `ColorProfile`, `learn_profile` (box, empty track), `empty_track_image`, `matches_frame`, `similarity`, `check_cars` (taught, not alike), `ColorDetector` (parts grouped into cars, best profile, size and line-end filters) |
| `src/camera/settings.py` | `id_mode` ("tag" or "color"), validated and saved |
| `src/camera/camera_source.py` | Uses `ColorDetector` in color mode, color preview with circles, `id_mode` and `mode_message` in status |
| `src/camera/video_test.py` | `analyze_frames` accepts a `ColorDetector` |
| `src/app/setup_store.py` | Learned colors per car in settings.json, deleted with the car; empty track picture in data/empty-track.png |
| `src/app/session_service.py` | CC-08 check when a race or qualifying is set up with the camera in color mode |
| `src/app/server.py` | `id_mode` in camera settings (kept when not sent, refused during a session), `GET /api/camera/colors`, `POST /api/camera/empty-track`, `POST /api/camera/colors/{car_id}` (learn from a box), video test with learned colors |
| `src/app/__main__.py` | Gives the camera the Garage cars' tag IDs and teams |
| `src/app/static/` | "Identify cars by" and "Car colors" (Empty track, Learn then drag a box, look-alike warning) on Camera setup; mode on the video test screen |
| `tests/camera/color_helpers.py` | Synthetic McLaren and Red Bull top views |
| `tests/camera/test_color_id_examples.py` | Learning, telling cars apart, one car never two, unknown colors, small spot, mono camera, reflection, box, rules, settings, live pass, video test |
| `tests/camera/test_color_id_properties.py` | Two cars anywhere apart: each found once near where it is (PBT-03) |
| `tests/app/test_color_mode_api_examples.py` | Setting kept with the camera, teaching and look-alikes, session checks, laps by color, simulation and tag mode unaffected, no change during a session, video test with learned colors |

Checked on recordings: live iPhone (one car at a time) 6 VER and 5 NOR crossings, none extra; IMG_3374 10 of 10, none extra.
