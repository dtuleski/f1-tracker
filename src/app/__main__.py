"""Entry point: ``python -m app`` (started by ./run.sh, US-17).

Picks a free port between 8000 and 8010 on 127.0.0.1, starts the server and
opens the browser. Set F1_TRACKER_NO_BROWSER=1 to skip opening the browser.
"""

from __future__ import annotations

import os
import socket
import threading
import webbrowser

import uvicorn

from camera.camera_source import CameraSource
from race_engine import ResultsStore, SystemClock

from .config import AppConfig, default_config
from .server import create_app
from .session_service import SessionService
from .setup_store import SetupStore
from .simulator import SimulatorSource
from .voice import MacVoice


def find_port(config: AppConfig) -> int:
    for port in range(config.first_port, config.last_port + 1):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((config.host, port))
                return port
            except OSError:
                continue
    raise SystemExit(f"No free port between {config.first_port} and {config.last_port}.")


def build_app(config: AppConfig):
    clock = SystemClock()
    store = SetupStore(config.data_dir)
    results = ResultsStore(config.results_dir)
    simulator = SimulatorSource(clock)
    camera = CameraSource(
        clock,
        settings=store.get_camera_settings,
        labels=lambda: {c.tag_id: f"#{c.number} {c.driver_code}" for c in store.list_cars()},
        color_cars=lambda: [
            (c.tag_id, p) for c in store.list_cars() if (p := store.get_color_profiles().get(c.id)) is not None
        ],
        empty_track=store.get_empty_track,
        gate_cars=lambda: [(c.tag_id, k) for c in store.list_cars() if (k := store.get_car_looks().get(c.id)) is not None],
    )
    voice = None
    if MacVoice.available():  # RC-16: speak with the Mac's own voices
        voice = MacVoice(store.get_voice_settings, store.save_voice_settings)
        voice.start()
    service = SessionService(store, results, config.sessions_dir, clock, simulator, sources={"camera": camera}, voice=voice)
    return create_app(service, store, results)


def main() -> None:
    config = default_config()
    port = find_port(config)
    url = f"http://{config.host}:{port}/"
    print(f"F1 Tracker is running at {url}  (press Ctrl+C to stop)", flush=True)
    if not os.environ.get("F1_TRACKER_NO_BROWSER"):
        threading.Timer(1.0, webbrowser.open, args=[url]).start()
    uvicorn.run(build_app(config), host=config.host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
