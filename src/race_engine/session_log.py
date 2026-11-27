"""Crash-safe session log (NFR-R1, NFR-R2).

Each session writes ``data/sessions/<session_id>.jsonl``: a header line, then
one line per event, flushed to disk before the screen updates. A log without
a closing line belongs to a session that was interrupted; ``recover`` replays
it, ends it at its last event and saves a results file.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .engine import RaceEngine
from .models import Car, Event, SessionType, Settings
from .results_store import ResultsStore
from .serialization import (
    car_from_dict,
    car_to_dict,
    event_from_dict,
    event_to_dict,
    settings_from_dict,
    settings_to_dict,
)


@dataclass(frozen=True)
class LoggedSession:
    path: Path
    session_id: str
    session_type: SessionType
    settings: Settings
    cars: tuple[Car, ...]
    started_at: str
    events: tuple[Event, ...]
    closed: bool


class SessionLog:
    """Append-only writer for one session."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._file = path.open("a", encoding="utf-8")

    @classmethod
    def create(
        cls,
        directory: Path,
        session_id: str,
        session_type: SessionType,
        settings: Settings,
        cars: tuple[Car, ...],
        started_at: str,
    ) -> "SessionLog":
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        log = cls(directory / f"{session_id}.jsonl")
        log._write(
            {
                "type": "header",
                "session_id": session_id,
                "session_type": session_type.value,
                "settings": settings_to_dict(settings),
                "cars": [car_to_dict(c) for c in cars],
                "started_at": started_at,
            }
        )
        return log

    def _write(self, record: dict) -> None:
        self._file.write(json.dumps(record) + "\n")
        self._file.flush()
        os.fsync(self._file.fileno())

    def append(self, event: Event) -> None:
        self._write({"type": "event", **event_to_dict(event)})

    def close(self, outcome: str) -> None:
        """Mark the session as closed (finished, cancelled or recovered)."""
        if self._file.closed:
            return
        self._write({"type": "closed", "outcome": outcome})
        self._file.close()


def read_log(path: Path) -> LoggedSession:
    """Read a session log. A half-written last line (crash during write) is skipped."""
    header: Optional[dict] = None
    events: list[Event] = []
    closed = False
    with Path(path).open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            kind = record.get("type")
            if kind == "header":
                header = record
            elif kind == "event":
                events.append(event_from_dict(record))
            elif kind == "closed":
                closed = True
    if header is None:
        raise ValueError(f"{path} has no header line")
    return LoggedSession(
        path=Path(path),
        session_id=header["session_id"],
        session_type=SessionType(header["session_type"]),
        settings=settings_from_dict(header["settings"]),
        cars=tuple(car_from_dict(c) for c in header["cars"]),
        started_at=header["started_at"],
        events=tuple(events),
        closed=closed,
    )


def find_unfinished(directory: Path) -> list[Path]:
    """Logs of sessions that never closed (the app or MacBook stopped mid-session)."""
    directory = Path(directory)
    if not directory.exists():
        return []
    unfinished = []
    for path in sorted(directory.glob("*.jsonl")):
        try:
            if not read_log(path).closed:
                unfinished.append(path)
        except (ValueError, KeyError):
            continue
    return unfinished


def rebuild_engine(logged: LoggedSession) -> RaceEngine:
    return RaceEngine.from_events(logged.session_type, logged.settings, logged.cars, logged.events)


def recover(path: Path, results: ResultsStore) -> Optional[Path]:
    """Replay an interrupted session, end it at its last event and save it.

    Returns the results file path, or None if the session never started
    (nothing to save). The log is marked closed either way.
    """
    logged = read_log(path)
    engine = rebuild_engine(logged)
    if not engine.is_over():
        engine.end_session(engine.now)
    saved: Optional[Path] = None
    if engine.is_finished():
        saved = results.save(engine.to_result(logged.started_at))
    log = SessionLog(Path(path))
    log.close("recovered")
    return saved
