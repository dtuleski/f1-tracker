"""Web server (component C9): page, setup and control actions, live updates.

Listens on 127.0.0.1 only (NFR-S1). Errors from setup and session rules are
returned as {"error": "<readable message>"} with status 400 (NFR-R4).
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from camera.capture import CameraError
from camera.color_id import MAX_PROFILE_SIMILARITY, ColorSetupError, similarity
from camera.light_gate import cars_alike
from camera.settings import CameraSettings, CameraSettingsError
from camera.tag_sheet import MAX_SIZE_MM, MIN_SIZE_MM, render_sheet
from camera.video_test import VideoTestError
from race_engine import Car, EngineError, ResultsStore, ValidationError
from race_engine.serialization import car_to_dict

from .session_service import SessionError, SessionService
from .setup_store import Defaults, SetupError, SetupStore
from .video_test_service import VideoTestService

STATIC_DIR = Path(__file__).parent / "static"


class CarIn(BaseModel):
    id: Optional[str] = None
    number: int
    driver_name: str
    driver_code: str
    team: str
    team_color: str
    tag_id: int


class DefaultsIn(BaseModel):
    laps: int
    qualifying_minutes: float
    jump_start_penalty_s: float
    min_lap_time_s: float
    track_length_m: float = 0.0


class RaceIn(BaseModel):
    car_ids: list[str]
    grid_order: list[str]
    laps: int
    jump_start_penalty_s: float
    min_lap_time_s: float
    track_length_m: float = 0.0


class QualifyingIn(BaseModel):
    car_ids: list[str]
    minutes: float
    min_lap_time_s: float
    track_length_m: float = 0.0


class CorrectIn(BaseModel):
    car_id: str
    delta: Literal[1, -1]


class CarRef(BaseModel):
    car_id: str


class SimIn(BaseModel):
    mode: Literal["keyboard", "auto"]


class SimKeyIn(BaseModel):
    slot: int = Field(ge=1, le=4)


class GridIn(BaseModel):
    car_ids: list[str]


class SourceIn(BaseModel):
    kind: Literal["sim", "camera"]


class CameraOpenIn(BaseModel):
    device_index: int = Field(default=0, ge=0, le=9)


class CameraSettingsIn(BaseModel):
    line_start: Optional[tuple[float, float]] = None
    line_end: Optional[tuple[float, float]] = None
    direction: Literal[1, -1] = 1
    roi_margin_px: int = 150
    tag_size_mm: float = 15.0
    id_mode: Optional[Literal["tag", "color", "gate"]] = None  # None keeps the saved choice


class LearnColorIn(BaseModel):
    box: tuple[float, float, float, float]  # x0, y0, x1, y1 as fractions of the image


class CommentaryIn(BaseModel):
    level: Literal["quiet", "normal", "chatty"]


class VoiceIn(BaseModel):
    on: bool = True
    lead: Optional[str] = None
    expert: Optional[str] = None


class VideoRunIn(BaseModel):
    line_start: Optional[tuple[float, float]] = None
    line_end: Optional[tuple[float, float]] = None
    direction: Literal[1, -1] = 1
    tag_size_mm: float = 25.0
    id_mode: Optional[Literal["tag", "color", "gate"]] = None  # None uses the camera setting


TAG_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>F1 Tracker tags</title>
<style>
  body {{ font-family: -apple-system, Helvetica, Arial, sans-serif; margin: 0; }}
  .bar {{ padding: 12px 16px; background: #15151e; color: #fff; display: flex; gap: 12px; align-items: center; }}
  @media print {{ .bar {{ display: none; }} @page {{ size: A4; margin: 0; }} }}
</style></head><body>
<form class="bar" method="get" action="/tags">
  <label>Black square size (mm)
    <input type="number" name="size_mm" min="{min_mm}" max="{max_mm}" step="1" value="{size}" data-testid="tags-size-input">
  </label>
  <button type="submit" data-testid="tags-update-button">Update</button>
  <button type="button" onclick="window.print()" data-testid="tags-print-button">Print</button>
  <span>Print at 100% (no "fit to page"), then measure the black square.</span>
</form>
{svg}
</body></html>"""


def create_app(
    service: SessionService, store: SetupStore, results: ResultsStore, video: Optional[VideoTestService] = None
) -> FastAPI:
    camera = service.sources.get("camera")
    video = video or VideoTestService(store.data_dir / "video-test")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if camera is not None:
            camera.attach_loop(asyncio.get_running_loop())  # type: ignore[attr-defined]
        yield
        video.close()
        if service.voice is not None:
            service.voice.close()
        service.shutdown()
        if camera is not None:
            camera.close()  # type: ignore[attr-defined]

    app = FastAPI(title="F1 Tracker", lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.middleware("http")
    async def no_stale_page(request: Request, call_next):
        # The browser must check for a newer page and script after an update,
        # otherwise new screens show up without the code that drives them.
        response = await call_next(request)
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.exception_handler(SetupError)
    @app.exception_handler(SessionError)
    @app.exception_handler(EngineError)
    @app.exception_handler(ValidationError)
    @app.exception_handler(CameraSettingsError)
    @app.exception_handler(CameraError)
    @app.exception_handler(VideoTestError)
    @app.exception_handler(ColorSetupError)
    async def rule_error(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=400, content={"error": str(exc)})

    # ----- page -----------------------------------------------------------

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    # ----- garage and defaults -------------------------------------------

    @app.get("/api/cars")
    async def list_cars() -> list[dict]:
        return [car_to_dict(c) for c in store.list_cars()]

    @app.post("/api/cars")
    async def save_car(car: CarIn) -> dict:
        saved = store.save_car(Car(id=car.id or "", **car.model_dump(exclude={"id"})))
        return car_to_dict(saved)

    @app.get("/api/cars/suggest-tag")
    async def suggest_tag() -> dict:
        return {"tag_id": store.suggest_tag_id()}

    @app.delete("/api/cars/{car_id}")
    async def delete_car(car_id: str) -> dict:
        store.delete_car(car_id)
        return {"ok": True}

    @app.get("/api/defaults")
    async def get_defaults() -> dict:
        return store.get_defaults().__dict__

    @app.put("/api/defaults")
    async def save_defaults(defaults: DefaultsIn) -> dict:
        return store.save_defaults(Defaults(**defaults.model_dump())).__dict__

    @app.post("/api/grid")
    async def default_grid(body: GridIn) -> dict:
        return {"grid_order": service.default_grid(body.car_ids)}

    # ----- session ------------------------------------------------------

    @app.get("/api/state")
    async def state() -> dict:
        return service.state()

    @app.post("/api/race")
    async def create_race(body: RaceIn) -> dict:
        return service.create_race(**body.model_dump())

    @app.post("/api/qualifying")
    async def create_qualifying(body: QualifyingIn) -> dict:
        return service.create_qualifying(**body.model_dump())

    @app.post("/api/session/start")
    async def start() -> dict:
        return await service.start()

    @app.post("/api/session/abort")
    async def abort() -> dict:
        return service.abort()

    @app.post("/api/session/correct")
    async def correct(body: CorrectIn) -> dict:
        return service.correct(body.car_id, body.delta)

    @app.post("/api/session/dnf")
    async def dnf(body: CarRef) -> dict:
        return service.dnf(body.car_id)

    @app.post("/api/session/end")
    async def end() -> dict:
        return service.end()

    @app.post("/api/session/close")
    async def close() -> dict:
        return service.close()

    # ----- simulation ----------------------------------------------------

    @app.post("/api/sim")
    async def sim_mode(body: SimIn) -> dict:
        set_mode = getattr(service.source, "set_mode", None)
        if set_mode is None:
            raise SessionError("Simulation is not the active crossing source.")
        set_mode(body.mode)
        service.notify()
        return service.state()

    @app.post("/api/sim/key")
    async def sim_key(body: SimKeyIn) -> dict:
        return service.sim_key(body.slot)

    # ----- crossing source and camera -----------------------------------

    @app.post("/api/source")
    async def use_source(body: SourceIn) -> dict:
        return service.use_source(body.kind)

    def require_camera():
        if camera is None:
            raise SessionError("This app was started without camera support.")
        return camera

    @app.get("/api/camera/status")
    async def camera_status() -> dict:
        return require_camera().camera_status()

    @app.post("/api/camera/open")
    async def camera_open(body: CameraOpenIn) -> dict:
        cam = require_camera()
        if service.source is cam and service.session_running():
            raise SessionError("The camera is in use by a running session.")
        store.save_camera_settings(replace(store.get_camera_settings(), device_index=body.device_index))
        cam.open(body.device_index)
        await asyncio.sleep(0)
        service.notify()
        return cam.camera_status()

    @app.post("/api/camera/close")
    async def camera_close() -> dict:
        cam = require_camera()
        if service.source is cam:
            service.use_source("sim")
        cam.close()
        service.notify()
        return cam.camera_status()

    @app.get("/api/camera/settings")
    async def get_camera_settings() -> dict:
        return store.get_camera_settings().to_dict()

    @app.put("/api/camera/settings")
    async def save_camera_settings(body: CameraSettingsIn) -> dict:
        current = store.get_camera_settings()
        id_mode = body.id_mode or current.id_mode
        if id_mode != current.id_mode and service.session_running():
            raise SessionError("Change how cars are identified between sessions, not during one.")
        new = CameraSettings(
            device_index=current.device_index,  # the camera choice is kept (CC-02)
            line_start=body.line_start,
            line_end=body.line_end,
            direction=body.direction,
            roi_margin_px=body.roi_margin_px,
            tag_size_mm=body.tag_size_mm,
            id_mode=id_mode,
        )
        store.save_camera_settings(new)
        if camera is not None:
            camera.configure(new)  # type: ignore[attr-defined]
        return new.to_dict()

    # ----- learned car colors (CC-13, CC-16) ----------------------------

    def color_summary() -> dict:
        """Learned state for the current mode: rear-wing colours (color) or whole cars (gate)."""
        gate = store.get_camera_settings().id_mode == "gate"
        profiles = store.get_color_profiles()
        looks = store.get_car_looks()
        cars = store.list_cars()

        def alike(a: str, b: str) -> bool:
            if gate:
                return a in looks and b in looks and cars_alike(looks[a], looks[b])
            return a in profiles and b in profiles and similarity(profiles[a].hist, profiles[b].hist) > MAX_PROFILE_SIMILARITY

        out = []
        for car in cars:
            learned = car.id in (looks if gate else profiles)
            same = [o.driver_code for o in cars if o.id != car.id and alike(car.id, o.id)]
            out.append({"car_id": car.id, "code": car.driver_code, "learned": learned, "looks_like": same})
        return {"empty_track": store.empty_track_time(), "cars": out, "mode": "gate" if gate else "color"}

    @app.get("/api/camera/colors")
    async def get_colors() -> dict:
        return color_summary()

    @app.post("/api/camera/empty-track")
    async def learn_empty_track() -> dict:
        if service.session_running():
            raise SessionError("Take the empty track between sessions, not during one.")
        image = await asyncio.to_thread(require_camera().learn_empty_track)
        store.save_empty_track(image)
        require_camera().colors_changed()
        return color_summary()

    @app.post("/api/camera/colors/{car_id}")
    async def learn_colors(car_id: str, body: LearnColorIn) -> dict:
        if store.get_car(car_id) is None:
            raise SetupError("That car no longer exists.")
        if service.session_running():
            raise SessionError("Teach colors between sessions, not during one.")
        if store.empty_track_time() is None:
            raise SetupError("Take the empty track first: remove the cars and press Empty track.")
        cam = require_camera()
        if store.get_camera_settings().id_mode == "gate":
            store.save_car_look(car_id, await asyncio.to_thread(cam.learn_look, body.box))  # LG-02
        else:
            store.save_color_profile(car_id, await asyncio.to_thread(cam.learn_color, body.box))
        cam.colors_changed()
        return color_summary()

    @app.get("/api/camera/preview.mjpg")
    async def camera_preview(once: bool = False):
        cam = require_camera()
        if once:
            jpeg = cam.preview_jpeg()
            if not jpeg:
                return JSONResponse(status_code=404, content={"error": "No camera image yet."})
            return Response(content=jpeg, media_type="image/jpeg")

        async def frames():
            last = None
            while True:
                jpeg = cam.preview_jpeg()
                if jpeg and jpeg is not last:
                    last = jpeg
                    yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
                await asyncio.sleep(0.1)

        return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")

    # ----- slow-motion video test (VT-01 to VT-10) -----------------------

    @app.post("/api/video-test/upload")
    async def video_upload(request: Request, name: str = "video.mov") -> dict:
        return await video.receive(name, request.stream(), asyncio.to_thread)

    @app.get("/api/video-test/frame.jpg")
    async def video_frame():
        jpeg = video.first_frame_jpeg()
        if not jpeg:
            return JSONResponse(status_code=404, content={"error": "Choose a video first."})
        return Response(content=jpeg, media_type="image/jpeg")

    @app.post("/api/video-test/run")
    async def video_run(body: VideoRunIn) -> dict:
        live = service.state()["session"]
        if live and not live["over"] and live["status"] != "ready":
            raise VideoTestError("Finish the running session first: the test would slow down live timing.")
        id_mode = body.id_mode or store.get_camera_settings().id_mode
        learned = store.get_car_looks() if id_mode == "gate" else store.get_color_profiles()
        cars = [(c.tag_id, learned[c.id]) for c in store.list_cars() if c.id in learned]
        return video.run(body.line_start, body.line_end, body.direction, body.tag_size_mm, id_mode, cars)

    @app.get("/api/video-test/status")
    async def video_status() -> dict:
        return video.status()

    # ----- commentary voice (RC-16 to RC-21) ---------------------------------

    def voice_view(refresh: bool = False) -> dict:
        voice = service.voice
        level = store.get_commentary_level()
        if voice is None:
            return {"engine": "browser", "voices": [], "level": level}
        voices = [v.to_dict() for v in voice.voices(refresh)]
        saved = store.get_voice_settings()
        return {**voice.status(), "voices": voices, "saved": saved.to_dict(), "level": level}

    @app.get("/api/voice")
    async def get_voice(refresh: bool = False) -> dict:
        return await asyncio.to_thread(voice_view, refresh)

    @app.put("/api/voice")
    async def put_voice(body: VoiceIn) -> dict:
        if service.voice is None:
            raise SessionError("This Mac can't speak with its own voices; the browser's voice is used.")
        names = {v.name for v in service.voice.voices()}
        for name in (body.lead, body.expert):
            if name and name not in names:
                raise SessionError(f"The voice {name} is not installed on this Mac.")
        service.voice.configure(body.on, body.lead, body.expert)
        service.notify()
        return voice_view()

    @app.put("/api/commentary")
    async def put_commentary(body: CommentaryIn) -> dict:
        store.save_commentary_level(body.level)  # RC-22: takes effect at once, also mid-session
        return voice_view()

    @app.post("/api/voice/test")
    async def test_voice() -> dict:
        if service.voice is None:
            raise SessionError("This Mac can't speak with its own voices; the browser's voice is used.")
        service.voice.test()
        return voice_view()

    @app.get("/tags", response_class=HTMLResponse)
    async def tag_sheet(size_mm: float = 15.0) -> HTMLResponse:
        size = min(MAX_SIZE_MM, max(MIN_SIZE_MM, size_mm))
        svg = render_sheet(store.list_cars(), size)
        return HTMLResponse(TAG_PAGE.format(svg=svg, size=f"{size:g}", min_mm=f"{MIN_SIZE_MM:g}", max_mm=f"{MAX_SIZE_MM:g}"))

    # ----- results and recovery -----------------------------------------

    @app.get("/api/results")
    async def list_results() -> list[str]:
        return [p.name for p in results.list_results()]

    @app.post("/api/recovery/{name}")
    async def recover(name: str) -> dict:
        return service.recover(name)

    # ----- live updates (NFR-R5) ----------------------------------------

    @app.websocket("/ws")
    async def live(ws: WebSocket) -> None:
        await ws.accept()
        queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=20)

        def push(state: dict) -> None:
            if queue.full():
                queue.get_nowait()  # drop the oldest; the newest state is what matters
            queue.put_nowait(state)

        unsubscribe = service.subscribe(push)
        try:
            await ws.send_json(service.state())
            while True:
                await ws.send_json(await queue.get())
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            unsubscribe()

    return app
