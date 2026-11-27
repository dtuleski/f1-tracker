"""Race Engine facade (component C1).

The engine stores every input as an event and recalculates standings from
the whole log (business-logic-model.md section 1). It never reads a clock:
every call carries its time.
"""

from __future__ import annotations

from datetime import datetime
from typing import Callable, Iterable, Optional, Sequence

from .models import (
    Car,
    Classification,
    Event,
    EventKind,
    Lap,
    Origin,
    QualifyingSettings,
    RaceSettings,
    SessionResult,
    SessionSnapshot,
    SessionType,
    Settings,
    Status,
)
from .qualifying import replay_qualifying
from .race import replay_race
from .state import SessionState
from .validation import validate_qualifying_settings, validate_race_settings

EventListener = Callable[[Event], None]

_ENDED = (Status.FINISHED, Status.CANCELLED)


class EngineError(Exception):
    """A command that doesn't fit the session (BR-04, BR-05). The message is shown to the user."""


class RaceEngine:
    def __init__(
        self,
        session_type: SessionType,
        settings: Settings,
        cars: Sequence[Car],
        events: Iterable[Event] = (),
        validate: bool = True,
    ) -> None:
        cars_by_id = {car.id: car for car in cars}
        if validate:
            if session_type is SessionType.RACE:
                if not isinstance(settings, RaceSettings):
                    raise EngineError("A race needs race settings.")
                validate_race_settings(settings, cars_by_id)
            else:
                if not isinstance(settings, QualifyingSettings):
                    raise EngineError("Qualifying needs qualifying settings.")
                validate_qualifying_settings(settings, cars_by_id)
        self.session_type = session_type
        self.settings = settings
        self.cars: tuple[Car, ...] = tuple(cars_by_id[car_id] for car_id in settings.car_ids)
        self._events: list[Event] = list(events)
        self._seq = max((e.seq for e in self._events), default=-1) + 1
        self._now = max((e.time for e in self._events), default=0.0)
        self._listeners: list[EventListener] = []
        self._cache: Optional[tuple[int, float, SessionState]] = None

    # ----- construction -------------------------------------------------

    @classmethod
    def new_race(cls, settings: RaceSettings, cars: Sequence[Car]) -> "RaceEngine":
        return cls(SessionType.RACE, settings, cars)

    @classmethod
    def new_qualifying(cls, settings: QualifyingSettings, cars: Sequence[Car]) -> "RaceEngine":
        return cls(SessionType.QUALIFYING, settings, cars)

    @classmethod
    def from_events(
        cls, session_type: SessionType, settings: Settings, cars: Sequence[Car], events: Iterable[Event]
    ) -> "RaceEngine":
        """Rebuild a session from a stored event log (crash recovery, NFR-R2)."""
        return cls(session_type, settings, cars, events=events, validate=False)

    def add_listener(self, listener: EventListener) -> None:
        """Called with every accepted event, before the caller asks for a snapshot (NFR-R1)."""
        self._listeners.append(listener)

    # ----- state ----------------------------------------------------------

    @property
    def events(self) -> tuple[Event, ...]:
        return tuple(self._events)

    @property
    def now(self) -> float:
        """Latest time seen in any event or tick."""
        return self._now

    def _state(self, now: Optional[float] = None) -> SessionState:
        t = self._now if now is None else max(self._now, now)
        if self._cache and self._cache[0] == len(self._events) and self._cache[1] == t:
            return self._cache[2]
        if self.session_type is SessionType.RACE:
            state = replay_race(self.settings, self._events, t)  # type: ignore[arg-type]
        else:
            state = replay_qualifying(self.settings, self._events, t)  # type: ignore[arg-type]
        self._cache = (len(self._events), t, state)
        return state

    @property
    def status(self) -> Status:
        return self._state().status

    def is_finished(self) -> bool:
        return self.status is Status.FINISHED

    def is_cancelled(self) -> bool:
        return self.status is Status.CANCELLED

    def is_over(self) -> bool:
        return self.status in _ENDED

    def snapshot(self, time: Optional[float] = None) -> SessionSnapshot:
        return self._state(time).snapshot

    def classification(self) -> Classification:
        return self._state().classification

    def laps(self, car_id: str) -> tuple[Lap, ...]:
        self._check_car(car_id)
        return tuple(self._state().progress[car_id].laps)

    def ignored(self) -> list[tuple[int, str]]:
        """Events kept in the log but without effect, with the reason (BR-11)."""
        return list(self._state().ignored)

    # ----- commands -------------------------------------------------------

    def _append(
        self,
        kind: EventKind,
        time: float,
        car_id: Optional[str] = None,
        origin: Optional[Origin] = None,
        target_seq: Optional[int] = None,
    ) -> Event:
        event = Event(seq=self._seq, kind=kind, time=time, car_id=car_id, origin=origin, target_seq=target_seq)
        self._seq += 1
        self._events.append(event)
        self._now = max(self._now, time)
        for listener in self._listeners:
            listener(event)
        return event

    def _check_car(self, car_id: str) -> None:
        if car_id not in self.settings.car_ids:
            raise EngineError(f"Car {car_id} is not in this session.")  # BR-04

    def _require(self, session_type: SessionType, statuses: tuple[Status, ...], action: str, time: float) -> None:
        if self.session_type is not session_type:
            raise EngineError(f"Cannot {action} in {self.session_type.value}.")
        status = self._state(time).status
        if status not in statuses:
            raise EngineError(f"Cannot {action} now (session is {status.value}).")  # BR-05

    def start_sequence_began(self, time: float) -> Event:
        self._require(SessionType.RACE, (Status.READY,), "start the lights", time)
        return self._append(EventKind.SEQUENCE_STARTED, time)

    def abort_sequence(self, time: float) -> Event:
        self._require(SessionType.RACE, (Status.SEQUENCE,), "abort the start", time)
        return self._append(EventKind.SEQUENCE_ABORTED, time)

    def lights_out(self, time: float) -> Event:
        self._require(SessionType.RACE, (Status.SEQUENCE,), "turn the lights out", time)
        return self._append(EventKind.LIGHTS_OUT, time)

    def start_qualifying(self, time: float) -> Event:
        self._require(SessionType.QUALIFYING, (Status.READY,), "start qualifying", time)
        return self._append(EventKind.QUALIFYING_STARTED, time)

    def crossing(self, car_id: str, time: float, origin: Origin = Origin.CAMERA) -> Optional[Event]:
        """Record a line crossing. Returns None if the session has ended (BR-06)."""
        self._check_car(car_id)
        if self.is_over():
            return None
        return self._append(EventKind.CROSSING, time, car_id=car_id, origin=origin)

    def add_lap(self, car_id: str, time: float) -> Optional[Event]:
        """Hand-added lap at ``time`` (BR-40)."""
        self._check_car(car_id)
        if self.is_over():
            return None
        running = (
            (Status.RUNNING, Status.CHEQUERED)
            if self.session_type is SessionType.RACE
            else (Status.RUNNING, Status.OVERTIME)
        )
        self._require(self.session_type, running, "add a lap", time)
        return self._append(EventKind.CROSSING, time, car_id=car_id, origin=Origin.MANUAL)

    def remove_last_lap(self, car_id: str) -> Optional[Event]:
        """Remove the car's most recent completed lap (BR-41). None if there is nothing to remove."""
        self._check_car(car_id)
        if self.is_over():
            return None
        progress = self._state().progress[car_id]
        if not progress.lap_end_seqs:
            return None
        return self._append(EventKind.LAP_REMOVED, self._now, car_id=car_id, target_seq=progress.lap_end_seqs[-1])

    def mark_dnf(self, car_id: str, time: float) -> Optional[Event]:
        """Retire a car (BR-43). None if it already finished or retired."""
        self._check_car(car_id)
        if self.is_over():
            return None
        progress = self._state(time).progress[car_id]
        if progress.dnf or progress.finished:
            return None
        return self._append(EventKind.DNF, time, car_id=car_id)

    def tick(self, time: float) -> None:
        """Move time forward (qualifying countdown, race clock). Not stored."""
        self._now = max(self._now, time)

    def end_session(self, time: float) -> Optional[Event]:
        """End now. Before lights out a race is cancelled (BR-74)."""
        if self.is_over():
            return None
        return self._append(EventKind.ENDED, time)

    # ----- results --------------------------------------------------------

    def to_result(self, started_at: datetime | str) -> SessionResult:
        """Frozen copy of a finished session for the results file (BR-120)."""
        if not self.is_finished():
            raise EngineError("Only a finished session can be saved.")
        state = self._state()
        penalty = self.settings.jump_start_penalty_s if isinstance(self.settings, RaceSettings) else 0.0
        return SessionResult(
            started_at=started_at.isoformat() if isinstance(started_at, datetime) else started_at,
            session_type=self.session_type,
            settings=self.settings,
            cars=self.cars,
            events=self.events,
            laps_per_car={car_id: tuple(p.laps) for car_id, p in state.progress.items()},
            penalties={car_id: penalty for car_id, p in state.progress.items() if p.jump_start},
            dnfs=tuple(car_id for car_id, p in state.progress.items() if p.dnf),
            classification=state.classification,
        )
