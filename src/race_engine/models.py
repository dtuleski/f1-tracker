"""Domain types for the race engine.

All times are seconds on the shared monotonic clock, unless a field says
"wall clock". Every type is immutable so snapshots and results can be
compared and stored safely.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Union


class SessionType(str, Enum):
    RACE = "race"
    QUALIFYING = "qualifying"


class Status(str, Enum):
    """Session status. Races use READY, SEQUENCE, RUNNING, CHEQUERED,
    FINISHED, CANCELLED. Qualifying uses READY, RUNNING, OVERTIME, FINISHED."""

    READY = "ready"
    SEQUENCE = "sequence"
    RUNNING = "running"
    CHEQUERED = "chequered"
    OVERTIME = "overtime"
    FINISHED = "finished"
    CANCELLED = "cancelled"


class Origin(str, Enum):
    """Where a crossing came from."""

    CAMERA = "camera"
    SIM = "sim"
    MANUAL = "manual"


class EventKind(str, Enum):
    SEQUENCE_STARTED = "sequence_started"
    SEQUENCE_ABORTED = "sequence_aborted"
    LIGHTS_OUT = "lights_out"
    QUALIFYING_STARTED = "qualifying_started"
    CROSSING = "crossing"
    LAP_REMOVED = "lap_removed"
    DNF = "dnf"
    ENDED = "ended"


class LapColor(str, Enum):
    PURPLE = "purple"
    GREEN = "green"
    NONE = "none"


class GapKind(str, Enum):
    LEADER = "leader"
    TIME = "time"
    LAPS = "laps"


class ClassificationStatus(str, Enum):
    CLASSIFIED = "classified"
    DNF = "dnf"


@dataclass(frozen=True)
class Car:
    id: str
    number: int
    driver_name: str
    driver_code: str
    team: str
    team_color: str
    tag_id: int


@dataclass(frozen=True)
class RaceSettings:
    car_ids: tuple[str, ...]
    grid_order: tuple[str, ...]
    laps: int
    jump_start_penalty_s: float = 5.0
    min_lap_time_s: float = 5.0


@dataclass(frozen=True)
class QualifyingSettings:
    car_ids: tuple[str, ...]
    duration_s: float = 180.0
    min_lap_time_s: float = 5.0


Settings = Union[RaceSettings, QualifyingSettings]


@dataclass(frozen=True)
class Event:
    """One entry in the session event log.

    ``seq`` is the arrival number assigned by the engine. ``target_seq`` is
    used by LAP_REMOVED to point at the crossing it removes.
    """

    seq: int
    kind: EventKind
    time: float
    car_id: Optional[str] = None
    origin: Optional[Origin] = None
    target_seq: Optional[int] = None


@dataclass(frozen=True)
class CrossingEvent:
    """A crossing source's report: the car wearing ``tag_id`` crossed the line at ``time``."""

    tag_id: int
    time: float
    origin: Origin = Origin.CAMERA


@dataclass(frozen=True)
class Lap:
    number: int
    start_time: float
    end_time: float
    eligible: bool
    manual: bool = False

    @property
    def time(self) -> float:
        return self.end_time - self.start_time


@dataclass(frozen=True)
class Gap:
    kind: GapKind
    seconds: Optional[float] = None
    laps: Optional[int] = None

    @staticmethod
    def leader() -> "Gap":
        return Gap(GapKind.LEADER)

    @staticmethod
    def of_time(seconds: float) -> "Gap":
        return Gap(GapKind.TIME, seconds=seconds)

    @staticmethod
    def of_laps(laps: int) -> "Gap":
        return Gap(GapKind.LAPS, laps=laps)


@dataclass(frozen=True)
class FastestLap:
    car_id: str
    time: float
    lap_number: int


@dataclass(frozen=True)
class StandingRow:
    position: int
    car_id: str
    laps: int
    last_lap: Optional[float]
    last_lap_color: LapColor
    last_lap_manual: bool
    best_lap: Optional[float]
    best_lap_purple: bool
    gap: Optional[Gap]
    interval: Optional[Gap]
    jump_start: bool
    penalty_s: float
    finished: bool
    dnf: bool


@dataclass(frozen=True)
class SessionSnapshot:
    session_type: SessionType
    status: Status
    clock: float
    lights_on: int
    current_lap: int
    total_laps: Optional[int]
    time_left: Optional[float]
    final_lap: bool
    chequered: bool
    fastest_lap: Optional[FastestLap]
    rows: tuple[StandingRow, ...]


@dataclass(frozen=True)
class ClassificationRow:
    position: int
    car_id: str
    laps: int
    total_time: Optional[float]
    best_lap: Optional[float]
    penalty_s: float
    gap: Optional[Gap]
    status: ClassificationStatus


@dataclass(frozen=True)
class Classification:
    session_type: SessionType
    rows: tuple[ClassificationRow, ...]
    winner_car_id: Optional[str]
    fastest_lap: Optional[FastestLap]


@dataclass(frozen=True)
class SessionResult:
    """Frozen copy of a finished session, as stored in a results file."""

    started_at: str  # wall clock, ISO 8601
    session_type: SessionType
    settings: Settings
    cars: tuple[Car, ...]
    events: tuple[Event, ...]
    laps_per_car: dict[str, tuple[Lap, ...]] = field(default_factory=dict)
    penalties: dict[str, float] = field(default_factory=dict)
    dnfs: tuple[str, ...] = ()
    classification: Optional[Classification] = None
