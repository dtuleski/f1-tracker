# Build Instructions

## Prerequisites
- **Machine**: MacBook Air M1 (macOS, Apple Silicon)
- **Python**: 3.11 or newer (`python3 --version`)
- **Project location**: outside iCloud-synced folders (`~/dev/f1-tracker`). iCloud offloads files when the disk is nearly full, which makes every file read slow.
- **Disk**: about 400 MB for the virtual environment
- **Runtime dependencies** (`requirements.txt`): fastapi 0.165.0, uvicorn 0.54.0, websockets 17.4, opencv-python 5.1.0.95 (brings NumPy)
- **Test dependencies** (`requirements-dev.txt`): the runtime list plus pytest 9.2.0, hypothesis 6.170.22, httpx2 2.16.2
- **Environment variables** (optional): `F1_TRACKER_DATA` (data folder, default `./data`), `F1_TRACKER_NO_BROWSER=1` (don't open the browser), `HYPOTHESIS_PROFILE` (`ci` or `dev`)

There is no compile step: Python and a plain web page.

## Steps

### 1. Install and start the app
```bash
cd ~/dev/f1-tracker
./run.sh
```
The first run creates `.venv/` and installs `requirements.txt`. Later runs reinstall only when `requirements.txt` changes.

### 2. Install test tools and run tests
```bash
./test.sh
```
Installs `requirements-dev.txt` into the same `.venv/` the first time.

### 3. Verify
- `./run.sh` prints `F1 Tracker is running at http://127.0.0.1:8000/` and the browser opens the Home screen.
- `./test.sh` ends with `199 passed`.
- Artifacts: none to build; data is written to `data/` (cars, settings, `results/`, `sessions/`).

## Troubleshooting

### `pip install` hangs or takes minutes
- **Cause**: the project or `.venv` is in an iCloud-synced folder and files were offloaded.
- **Fix**: keep the project in `~/dev`. Check with `find . -flags +dataless | wc -l` (should be 0).

### Port already in use
- The app tries ports 8000 to 8010 and prints the one it uses. To stop an old copy: `lsof -nP -iTCP:8000 -sTCP:LISTEN`, then `kill <PID>`.

### OpenCV wheel fails to install
- **Cause**: an old pip. **Fix**: `.venv/bin/python -m pip install --upgrade pip`, then rerun `./run.sh`.
