# Code Summary: Identify Cars by Color

| File | What it does |
|---|---|
| `src/camera/color_id.py` | `TEAM_COLORS` (McLaren papaya, Red Bull red), `ColorDetector` (blobs, naming, line-end filter), `check_cars`, `has_color` |
| `src/camera/settings.py` | `id_mode` ("tag" or "color"), validated and saved |
| `src/camera/camera_source.py` | Uses `ColorDetector` in color mode, color preview with circles, `id_mode` and `mode_message` in status |
| `src/camera/video_test.py` | `analyze_frames` accepts a `ColorDetector` |
| `src/app/session_service.py` | CC-08 check when a race or qualifying is set up with the camera in color mode |
| `src/app/server.py` | `id_mode` in camera settings (kept when not sent, refused during a session) and in the video test run |
| `src/app/__main__.py` | Gives the camera the Garage cars' tag IDs and teams |
| `src/app/static/` | "Identify cars by" on Camera setup and on the video test screen |
| `tests/camera/color_helpers.py` | Synthetic McLaren and Red Bull top views |
| `tests/camera/test_color_id_examples.py` | Naming, empty track, garage filter, same team, mono camera, reflection, box, rules, settings, live pass, video test |
| `tests/camera/test_color_id_properties.py` | Two cars anywhere apart: each found once near where it is (PBT-03) |
| `tests/app/test_color_mode_api_examples.py` | Setting kept with the camera, session checks, simulation and tag mode unaffected, no change during a session, video test by color and by tag |
