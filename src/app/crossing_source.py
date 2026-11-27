"""Crossing source interface (component C3).

A crossing source turns the real world (camera) or a simulation into
CrossingEvent(tag_id, time, origin) reports. Exactly one is active.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Protocol, Sequence

from race_engine import Car, CrossingEvent, SessionType

CrossingHandler = Callable[[CrossingEvent], None]


@dataclass(frozen=True)
class SourceStatus:
    kind: str  # "sim" or "camera"
    running: bool
    detail: dict[str, Any] = field(default_factory=dict)


class CrossingSource(Protocol):
    kind: str

    def start(self, on_crossing: CrossingHandler) -> None:
        """Begin reporting crossings to ``on_crossing``."""

    def stop(self) -> None:
        """Stop reporting crossings."""

    def status(self) -> SourceStatus: ...

    def session_started(self, time: float, cars: Sequence[Car], session_type: SessionType) -> None:
        """Called at lights out (race) or at the start of qualifying."""

    def session_ended(self) -> None:
        """Called when the session ends or is cancelled."""
