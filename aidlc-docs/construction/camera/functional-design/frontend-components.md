# Frontend Components: Unit 3 Camera and Tags

Added to the existing page (`src/app/static/`). Every control has a `data-testid`.

## Home screen changes
- **Crossings card**: source buttons "Simulation" and "Camera" (`home-source-sim-button`, `home-source-camera-button`). Camera is disabled until the camera is running (CR-31). Both are disabled during a session (CR-30).
- **Camera setup button** (`home-camera-button`) in the main menu.
- **Warning** if the camera is the source and disconnected (NFR-R3), also shown on the Timing screen header.

## Camera Setup screen (`camera-screen`)
| Part | Behavior | API |
|---|---|---|
| Device picker and Open/Close (`camera-device-select`, `camera-open-button`, `camera-close-button`) | Opens camera 0 to 3 | `POST /api/camera/open`, `POST /api/camera/close` |
| Live preview (`camera-preview-image`) | MJPEG image; click twice to set line start and end | `GET /api/camera/preview.mjpg` |
| Direction button (`camera-direction-button`) | Flips the arrow | part of settings save |
| Search margin input (`camera-margin-input`) | 40 to 400 px | part of settings save |
| Save line (`camera-save-button`) | Saves line, direction, margin | `PUT /api/camera/settings` |
| Status panel (`camera-status`) | State, resolution, measured fps, processing ms, message | `GET /api/camera/status` every second |
| Car check list (`camera-seen-list`) | Each registered car: seen in last 3 s or "not seen"; frames in last pass | status |
| Unknown tags (`camera-unknown-tags`) | Tag IDs seen that no car uses | status |
| Tag sheet link (`camera-tag-sheet-link`) | Opens printable sheet in a new tab | `GET /tags?size_mm=15` |

## Tag sheet page (`/tags`)
- Plain printable page with an SVG in millimetres; size picker (10 to 25 mm) and a Print button. Instructions: print at 100%, measure the black square.

## Garage changes
- Tag ID field limited to 0 to 34, prefilled with the lowest free ID when adding a car (CR-01, CR-02).
