"""Session Service (component C5, services S1 and S5).

Runs one qualifying session or race from setup to saved results: start
lights timer, crossings from the active source, corrections, live updates,
session log (written before each update, NFR-R1), results file and crash
recovery (NFR-R2).
"""

from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

from race_engine import (
    Car,
    CrossingEvent,
    EngineError,
    QualifyingSettings,
    RaceEngine,
    RaceSettings,
    ResultsStore,
    SessionType,
    Status,
    ValidationError,
    plan_start,
)
from race_engine.clock import Clock
from race_engine.session_log import SessionLog, find_unfinished, read_log, recover

from camera.color_id import ColorSetupError, check_cars
from camera.light_gate import check_looks

from .commentary import Commentator
from .crossing_source import CrossingSource
from .setup_store import SetupError, SetupStore, check_track_length
from .snapshot_view import session_view

Sleep = Callable[[float], Awaitable[None]]
Subscriber = Callable[[dict[str, Any]], None]

RUNNING_STATUSES = (Status.RUNNING, Status.CHEQUERED, Status.OVERTIME)


class SessionError(Exception):
    """A session action that can't be done now. The message is shown to the user."""


@dataclass
class ActiveSession:
    session_id: str
    engine: RaceEngine
    by_tag: dict[int, str]
    log: SessionLog
    started_at: str
    closed: bool = False
    result_file: Optional[str] = None
    track_length_m: float = 0.0
    commentator: Optional[Commentator] = None


class SessionService:
    def __init__(
        self,
        store: SetupStore,
        results: ResultsStore,
        sessions_dir: Path,
        clock: Clock,
        source: CrossingSource,
        rng: Optional[random.Random] = None,
        sleep: Sleep = asyncio.sleep,
        tick_interval: Optional[float] = 0.1,
        sources: Optional[dict[str, CrossingSource]] = None,
        voice=None,
    ) -> None:
        self.voice = voice  # RC-16: speaks new commentary lines on the Mac, if set
        self.store = store
        self.results = results
        self.sessions_dir = Path(sessions_dir)
        self.clock = clock
        self.source = source
        self.sources: dict[str, CrossingSource] = dict(sources or {})
        self.sources.setdefault(source.kind, source)
        self._rng = rng or random.Random()
        self._sleep = sleep
        self._tick_interval = tick_interval
        self._session: Optional[ActiveSession] = None
        self._subscribers: list[Subscriber] = []
        self._sequence_task: Optional[asyncio.Task] = None
        self._tick_task: Optional[asyncio.Task] = None
        self._unknown_tags: set[int] = set()
        self.source.start(self.on_crossing)

    # ----- state and subscribers -----------------------------------------

    @property
    def engine(self) -> Optional[RaceEngine]:
        return self._session.engine if self._session else None

    @property
    def sequence_task(self) -> Optional[asyncio.Task]:
        return self._sequence_task

    def subscribe(self, subscriber: Subscriber) -> Callable[[], None]:
        self._subscribers.append(subscriber)

        def unsubscribe() -> None:
            if subscriber in self._subscribers:
                self._subscribers.remove(subscriber)

        return unsubscribe

    def state(self) -> dict[str, Any]:
        session = None
        if self._session and not self._session.closed:
            session = session_view(
                self._session.engine,
                self.clock.now(),
                self._session.session_id,
                self._session.result_file,
                self._session.track_length_m,
            )
            commentator = self._session.commentator
            session["commentary"] = commentator.recent() if commentator else []
        status = self.source.status()
        camera = self.sources.get("camera")
        return {
            "session": session,
            "source": {"kind": status.kind, "running": status.running, **status.detail},
            "sources": sorted(self.sources),
            "camera": camera.camera_status() if camera is not None else None,  # type: ignore[attr-defined]
            "unknown_tags": sorted(self._unknown_tags),
            "voice": self.voice.status() if self.voice is not None else {"engine": "browser"},
            "recovery": [p.name for p in find_unfinished(self.sessions_dir) if not self._is_current_log(p)],
        }

    def _is_current_log(self, path: Path) -> bool:
        return self._session is not None and self._session.log.path == path

    def _commentate(self) -> None:
        """RC-02: let the commentator see the latest standings before they are sent out."""
        session = self._session
        if session is None or session.closed or session.commentator is None:
            return
        engine = session.engine
        now = self.clock.now()
        try:
            snap = engine.snapshot(now)
            laps = {c.id: engine.laps(c.id) for c in engine.cars}
            classification = engine.classification() if snap.status is Status.FINISHED else None
            new = session.commentator.observe(snap, laps, now, classification)
            if self.voice is not None and new:
                self.voice.say(new)
        except Exception:  # commentary must never stop the timing
            pass

    def notify(self) -> None:
        self._commentate()
        state = self.state()
        for subscriber in list(self._subscribers):
            subscriber(state)

    # ----- creating sessions ---------------------------------------------

    def _require_no_running_session(self) -> None:
        if self._session and not self._session.closed and not self._session.engine.is_over():
            raise SessionError("A session is still running. End it first.")

    def _cars(self, car_ids: list[str]) -> list[Car]:
        garage = {c.id: c for c in self.store.list_cars()}
        missing = [i for i in car_ids if i not in garage]
        if missing:
            raise SessionError("Some picked cars are no longer in the garage.")
        return [garage[i] for i in car_ids]

    @staticmethod
    def _check_track_length(track_length_m: float) -> None:
        try:
            check_track_length(track_length_m)
        except SetupError as e:
            raise SessionError(str(e)) from e

    def _check_identification(self, cars: list[Car], source_kind: str) -> None:
        """CC-08: in color mode the camera must be able to tell the session's cars apart."""
        mode = self.store.get_camera_settings().id_mode
        if source_kind != "camera" or mode not in ("color", "gate"):
            return
        try:
            if mode == "gate":
                check_looks((c.driver_code, self.store.get_car_looks().get(c.id)) for c in cars)
            else:
                profiles = self.store.get_color_profiles()
                check_cars((c.driver_code, profiles.get(c.id)) for c in cars)
        except ColorSetupError as e:
            raise SessionError(str(e)) from e

    def _open(self, engine: RaceEngine, session_type: SessionType, track_length_m: float = 0.0) -> dict[str, Any]:
        wall = self.clock.wall_time()
        session_id = f"{wall.strftime('%Y-%m-%d_%H-%M-%S')}_{session_type.value}"
        log = SessionLog.create(
            self.sessions_dir, session_id, session_type, engine.settings, engine.cars, wall.isoformat()
        )
        engine.add_listener(log.append)
        self._session = ActiveSession(
            session_id=session_id,
            engine=engine,
            by_tag={c.tag_id: c.id for c in engine.cars},
            log=log,
            started_at=wall.isoformat(),
            track_length_m=track_length_m,
            commentator=Commentator(
                engine.cars,
                session_type,
                total_laps=getattr(engine.settings, "laps", None),
                duration_s=getattr(engine.settings, "duration_s", None),
                jump_start_penalty_s=getattr(engine.settings, "jump_start_penalty_s", 5.0),
                track_length_m=track_length_m,
                rng=random.Random(session_id),
                level=self.store.get_commentary_level,
            ),
        )
        self._unknown_tags = set()
        self.notify()
        return self.state()

    def create_race(
        self,
        car_ids: list[str],
        grid_order: list[str],
        laps: int,
        jump_start_penalty_s: float,
        min_lap_time_s: float,
        track_length_m: float = 0.0,
    ) -> dict[str, Any]:
        self._require_no_running_session()
        self._check_track_length(track_length_m)
        cars = self._cars(car_ids)
        self._check_identification(cars, self.source.kind)
        settings = RaceSettings(
            car_ids=tuple(car_ids),
            grid_order=tuple(grid_order),
            laps=laps,
            jump_start_penalty_s=jump_start_penalty_s,
            min_lap_time_s=min_lap_time_s,
        )
        try:
            engine = RaceEngine.new_race(settings, cars)
        except (ValidationError, EngineError) as e:
            raise SessionError(str(e)) from e
        return self._open(engine, SessionType.RACE, track_length_m)

    def create_qualifying(
        self, car_ids: list[str], minutes: float, min_lap_time_s: float, track_length_m: float = 0.0
    ) -> dict[str, Any]:
        self._require_no_running_session()
        self._check_track_length(track_length_m)
        cars = self._cars(car_ids)
        self._check_identification(cars, self.source.kind)
        settings = QualifyingSettings(car_ids=tuple(car_ids), duration_s=minutes * 60, min_lap_time_s=min_lap_time_s)
        try:
            engine = RaceEngine.new_qualifying(settings, cars)
        except (ValidationError, EngineError) as e:
            raise SessionError(str(e)) from e
        return self._open(engine, SessionType.QUALIFYING, track_length_m)

    def default_grid(self, car_ids: list[str]) -> list[str]:
        """Latest qualifying order for these cars, then any others in the given order (BR-100)."""
        order = [i for i in self.store.get_last_qualifying_order() if i in car_ids]
        return order + [i for i in car_ids if i not in order]

    # ----- running -------------------------------------------------------

    def _active(self) -> ActiveSession:
        if not self._session or self._session.closed:
            raise SessionError("There is no session. Set up qualifying or a race first.")
        return self._session

    def _run(self, action: Callable[[], Any]) -> Any:
        try:
            return action()
        except (EngineError, ValidationError) as e:
            raise SessionError(str(e)) from e

    async def start(self) -> dict[str, Any]:
        session = self._active()
        engine = session.engine
        now = self.clock.now()
        if engine.session_type is SessionType.RACE:
            self._run(lambda: engine.start_sequence_began(now))
            plan = plan_start(now, self._rng)
            self._sequence_task = asyncio.get_running_loop().create_task(self._run_sequence(plan))
        else:
            self._run(lambda: engine.start_qualifying(now))
            self.source.session_started(now, engine.cars, engine.session_type)
            self._start_ticks()
        self.notify()
        return self.state()

    async def _sleep_until(self, t: float) -> None:
        delay = t - self.clock.now()
        if delay > 0:
            await self._sleep(delay)

    async def _run_sequence(self, plan) -> None:
        engine = self._active().engine
        for light_time in plan.light_times[1:]:
            await self._sleep_until(light_time)
            self.notify()
        await self._sleep_until(plan.lights_out_time)
        if engine.status is not Status.SEQUENCE:
            return
        now = self.clock.now()
        engine.lights_out(now)
        self.source.session_started(now, engine.cars, engine.session_type)
        self._start_ticks()
        self.notify()

    def _start_ticks(self) -> None:
        if self._tick_interval is None:
            return
        self._stop_ticks()
        self._tick_task = asyncio.get_running_loop().create_task(self._ticks())

    def _stop_ticks(self) -> None:
        if self._tick_task is not None:
            self._tick_task.cancel()
            self._tick_task = None

    async def _ticks(self) -> None:
        assert self._tick_interval is not None
        while self._session and not self._session.engine.is_over():
            await self._sleep(self._tick_interval)
            if self._session is None:
                return
            self._session.engine.tick(self.clock.now())
            self.notify()

    def abort(self) -> dict[str, Any]:
        engine = self._active().engine
        self._run(lambda: engine.abort_sequence(self.clock.now()))
        if self._sequence_task is not None:
            self._sequence_task.cancel()
            self._sequence_task = None
        self.notify()
        return self.state()

    def on_crossing(self, event: CrossingEvent) -> None:
        """Called by the active crossing source."""
        session = self._session
        if session is None or session.closed or session.engine.is_over():
            return
        car_id = session.by_tag.get(event.tag_id)
        if car_id is None:
            self._unknown_tags.add(event.tag_id)
            return
        session.engine.crossing(car_id, event.time, event.origin)
        self._after_event()

    def correct(self, car_id: str, delta: int) -> dict[str, Any]:
        engine = self._active().engine
        if delta == 1:
            self._run(lambda: engine.add_lap(car_id, self.clock.now()))
        elif delta == -1:
            self._run(lambda: engine.remove_last_lap(car_id))
        else:
            raise SessionError("A correction is +1 or -1 lap.")
        self._after_event()
        return self.state()

    def dnf(self, car_id: str) -> dict[str, Any]:
        engine = self._active().engine
        self._run(lambda: engine.mark_dnf(car_id, self.clock.now()))
        self._after_event()
        return self.state()

    def end(self) -> dict[str, Any]:
        engine = self._active().engine
        if self._sequence_task is not None:
            self._sequence_task.cancel()
            self._sequence_task = None
        self._run(lambda: engine.end_session(self.clock.now()))
        self._after_event()
        return self.state()

    def close(self) -> dict[str, Any]:
        """Leave the results screen. Only allowed once the session is over."""
        session = self._active()
        if not session.engine.is_over():
            raise SessionError("End the session before closing it.")
        session.closed = True
        self.notify()
        return self.state()

    def sim_key(self, slot: int) -> dict[str, Any]:
        session = self._active()
        key_crossing = getattr(self.source, "key_crossing", None)
        if key_crossing is None:
            raise SessionError("Keyboard crossings only work in simulation mode.")
        if session.engine.is_over():
            return self.state()
        key_crossing(slot, session.engine.cars)
        return self.state()

    def _after_event(self) -> None:
        session = self._session
        if session is None:
            return
        engine = session.engine
        if engine.is_over() and session.result_file is None:
            self._finish(session)
        self.notify()

    def _finish(self, session: ActiveSession) -> None:
        engine = session.engine
        self._stop_ticks()
        self.source.session_ended()
        if engine.is_finished():
            path = self.results.save(engine.to_result(session.started_at))
            session.result_file = path.name
            if engine.session_type is SessionType.QUALIFYING:
                self.store.save_last_qualifying_order([r.car_id for r in engine.classification().rows])
            session.log.close("finished")
        else:
            session.result_file = ""
            session.log.close("cancelled")

    # ----- crossing source -------------------------------------------------

    def session_running(self) -> bool:
        return bool(self._session and not self._session.closed and not self._session.engine.is_over())

    def use_source(self, kind: str) -> dict[str, Any]:
        """Switch between simulation and camera (CR-30, CR-31)."""
        new = self.sources.get(kind)
        if new is None:
            raise SessionError(f"Unknown crossing source: {kind}.")
        if new is self.source:
            return self.state()
        if self.session_running():
            raise SessionError("Finish or end the session before switching between simulation and camera.")
        if kind == "camera" and not new.status().running:
            raise SessionError("Open the camera in Camera setup first.")
        self.source.stop()
        self.source = new
        self.source.start(self.on_crossing)
        self.notify()
        return self.state()

    # ----- recovery -------------------------------------------------------

    def recover(self, name: str) -> dict[str, Any]:
        """Recover an interrupted session log by file name (NFR-R2)."""
        candidates = {p.name: p for p in find_unfinished(self.sessions_dir) if not self._is_current_log(p)}
        path = candidates.get(name)
        if path is None:
            raise SessionError("That interrupted session was not found.")
        logged = read_log(path)
        saved = recover(path, self.results)
        if saved is not None and logged.session_type is SessionType.QUALIFYING:
            result = self.results.load(saved)
            if result.classification is not None:
                self.store.save_last_qualifying_order([r.car_id for r in result.classification.rows])
        self.notify()
        return {"result_file": saved.name if saved else None, **self.state()}

    # ----- shutdown -------------------------------------------------------

    def shutdown(self) -> None:
        """Stop timers and the source. A running session's log stays open so it can be recovered."""
        for task in (self._sequence_task, self._tick_task):
            if task is not None:
                task.cancel()
        self.source.stop()
