"""Race engine: F1 race and qualifying rules, start light timing, results files.

Standard library only. Nothing here imports the app or camera code.
"""

from .clock import Clock, FakeClock, SystemClock
from .engine import EngineError, RaceEngine
from .models import (
    Car,
    Classification,
    ClassificationRow,
    ClassificationStatus,
    CrossingEvent,
    Event,
    EventKind,
    FastestLap,
    Gap,
    GapKind,
    Lap,
    LapColor,
    Origin,
    QualifyingSettings,
    RaceSettings,
    SessionResult,
    SessionSnapshot,
    SessionType,
    StandingRow,
    Status,
)
from .results_store import ResultsStore
from .start_sequence import StartPlan, lights_on_at, plan_start
from .validation import ValidationError

__all__ = [
    "Car",
    "Classification",
    "ClassificationRow",
    "ClassificationStatus",
    "Clock",
    "CrossingEvent",
    "EngineError",
    "Event",
    "EventKind",
    "FakeClock",
    "FastestLap",
    "Gap",
    "GapKind",
    "Lap",
    "LapColor",
    "Origin",
    "QualifyingSettings",
    "RaceEngine",
    "RaceSettings",
    "ResultsStore",
    "SessionResult",
    "SessionSnapshot",
    "SessionType",
    "StandingRow",
    "StartPlan",
    "Status",
    "SystemClock",
    "ValidationError",
    "lights_on_at",
    "plan_start",
]
