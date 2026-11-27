"""Recalculated session state shared by race and qualifying replay."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional

from .models import (
    Classification,
    Event,
    EventKind,
    FastestLap,
    Lap,
    LapColor,
    SessionSnapshot,
    Status,
)


@dataclass
class CarProgress:
    """Per-car progress rebuilt from the event log."""

    car_id: str
    order_index: int  # grid slot (race) or settings order (qualifying)
    start_crossed: bool = False  # race: crossed the line since the sequence began
    jump_start: bool = False
    last_counted: Optional[float] = None
    last_counted_manual: bool = False
    laps: list[Lap] = field(default_factory=list)
    lap_end_seqs: list[int] = field(default_factory=list)
    finished: bool = False
    dnf: bool = False

    def best_lap(self) -> Optional[Lap]:
        eligible = [lap for lap in self.laps if lap.eligible]
        if not eligible:
            return None
        return min(eligible, key=lambda lap: (lap.time, lap.end_time))


@dataclass
class SessionState:
    status: Status
    progress: dict[str, CarProgress]
    snapshot: SessionSnapshot
    classification: Classification
    ignored: list[tuple[int, str]]
    sequence_started_at: Optional[float] = None
    lights_out_at: Optional[float] = None
    qualifying_started_at: Optional[float] = None
    chequered_at: Optional[float] = None
    ended_at: Optional[float] = None


def ordered_events(events: Iterable[Event]) -> list[Event]:
    """Events to replay: removals applied, sorted by time (ties keep arrival order)."""
    events = list(events)
    removed = {e.target_seq for e in events if e.kind is EventKind.LAP_REMOVED}
    kept = [e for e in events if e.kind is not EventKind.LAP_REMOVED and e.seq not in removed]
    return sorted(kept, key=lambda e: (e.time, e.seq))


def fastest_lap(progress: Iterable[CarProgress]) -> Optional[FastestLap]:
    """Smallest eligible lap of any car; on a tie the lap set first wins (BR-60)."""
    best: Optional[tuple[float, float, str, int]] = None
    for p in progress:
        for lap in p.laps:
            if not lap.eligible:
                continue
            candidate = (lap.time, lap.end_time, p.car_id, lap.number)
            if best is None or candidate[:2] < best[:2]:
                best = candidate
    if best is None:
        return None
    return FastestLap(car_id=best[2], time=best[0], lap_number=best[3])


def last_lap_color(p: CarProgress, fastest: Optional[FastestLap]) -> LapColor:
    """Purple for the session's fastest lap, green for a personal best (BR-61 to BR-63)."""
    if not p.laps:
        return LapColor.NONE
    last = p.laps[-1]
    if not last.eligible:
        return LapColor.NONE
    if fastest is not None and fastest.car_id == p.car_id and fastest.lap_number == last.number:
        return LapColor.PURPLE
    best = p.best_lap()
    if best is not None and best.number == last.number:
        return LapColor.GREEN
    return LapColor.NONE
