"""Qualifying replay: rebuilds qualifying standings from the event log.

Implements business rules BR-90 to BR-99.
"""

from __future__ import annotations

from typing import Iterable, Optional

from .models import (
    Classification,
    ClassificationRow,
    ClassificationStatus,
    Event,
    EventKind,
    Gap,
    Lap,
    Origin,
    QualifyingSettings,
    SessionSnapshot,
    SessionType,
    StandingRow,
    Status,
)
from .state import CarProgress, SessionState, fastest_lap, last_lap_color, ordered_events


def replay_qualifying(settings: QualifyingSettings, events: Iterable[Event], now: float) -> SessionState:
    progress = {car_id: CarProgress(car_id, i) for i, car_id in enumerate(settings.car_ids)}
    ignored: list[tuple[int, str]] = []
    status = Status.READY
    started_at: Optional[float] = None
    time_zero: Optional[float] = None
    ended_at: Optional[float] = None

    for ev in ordered_events(events):
        if status is Status.FINISHED:
            ignored.append((ev.seq, "session ended"))
            continue
        if status is Status.RUNNING and time_zero is not None and ev.time >= time_zero:
            status = Status.OVERTIME  # BR-93
        kind = ev.kind
        if kind is EventKind.QUALIFYING_STARTED:
            if status is Status.READY:
                status, started_at = Status.RUNNING, ev.time
                time_zero = ev.time + settings.duration_s
        elif kind is EventKind.CROSSING:
            p = progress.get(ev.car_id or "")
            if p is None:
                ignored.append((ev.seq, "unknown car"))
                continue
            _crossing(ev, p, status, settings, ignored)
        elif kind is EventKind.DNF:
            p = progress.get(ev.car_id or "")
            if p is not None and not p.finished and not p.dnf:
                p.dnf = True  # BR-99: retire keeps times
        elif kind is EventKind.ENDED:
            status, ended_at = Status.FINISHED, ev.time

        if status in (Status.RUNNING, Status.OVERTIME) and all(p.finished or p.dnf for p in progress.values()):
            status, ended_at = Status.FINISHED, ev.time

    if status is Status.RUNNING and time_zero is not None and now >= time_zero:
        status = Status.OVERTIME

    snapshot = _snapshot(settings, progress, status, now, started_at, time_zero, ended_at)
    classification = _classification(progress)
    return SessionState(
        status=status,
        progress=progress,
        snapshot=snapshot,
        classification=classification,
        ignored=ignored,
        qualifying_started_at=started_at,
        ended_at=ended_at,
    )


def _crossing(
    ev: Event, p: CarProgress, status: Status, settings: QualifyingSettings, ignored: list[tuple[int, str]]
) -> None:
    manual = ev.origin is Origin.MANUAL
    if status is Status.READY:
        ignored.append((ev.seq, "before qualifying start"))
        return
    if p.dnf or p.finished:
        ignored.append((ev.seq, "car done"))
        return
    if p.last_counted is None:
        if status is Status.OVERTIME:
            p.finished = True  # BR-95: no lap in progress at time zero
            return
        p.last_counted = ev.time  # BR-91: out lap done, timed lap starts
        p.last_counted_manual = manual
        return
    if not manual and ev.time - p.last_counted < settings.min_lap_time_s:
        ignored.append((ev.seq, "under minimum lap time"))
        return
    p.laps.append(
        Lap(
            number=len(p.laps) + 1,
            start_time=p.last_counted,
            end_time=ev.time,
            eligible=not manual and not p.last_counted_manual,
            manual=manual,
        )
    )
    p.lap_end_seqs.append(ev.seq)
    p.last_counted = ev.time
    p.last_counted_manual = manual
    if status is Status.OVERTIME:
        p.finished = True  # BR-94: lap in progress counts, then done


def ranked(progress: Iterable[CarProgress]) -> list[CarProgress]:
    """BR-97: best eligible lap first; ties to the car that set it first; no time last."""

    def key(p: CarProgress) -> tuple:
        best = p.best_lap()
        if best is None:
            return (1, 0.0, 0.0, p.order_index)
        return (0, best.time, best.end_time, p.order_index)

    return sorted(progress, key=key)


def _gaps(ordered: list[CarProgress]) -> list[tuple[Optional[Gap], Optional[Gap]]]:
    out: list[tuple[Optional[Gap], Optional[Gap]]] = []
    pole = ordered[0].best_lap() if ordered else None
    for i, p in enumerate(ordered):
        best = p.best_lap()
        if best is None or pole is None:
            out.append((None, None))
        elif i == 0:
            out.append((Gap.leader(), None))
        else:
            ahead = ordered[i - 1].best_lap()
            interval = Gap.of_time(best.time - ahead.time) if ahead else None
            out.append((Gap.of_time(best.time - pole.time), interval))
    return out


def _snapshot(
    settings: QualifyingSettings,
    progress: dict[str, CarProgress],
    status: Status,
    now: float,
    started_at: Optional[float],
    time_zero: Optional[float],
    ended_at: Optional[float],
) -> SessionSnapshot:
    ordered = ranked(progress.values())
    fastest = fastest_lap(ordered)
    gaps = _gaps(ordered)
    rows = []
    for i, p in enumerate(ordered):
        best = p.best_lap()
        rows.append(
            StandingRow(
                position=i + 1,
                car_id=p.car_id,
                laps=len(p.laps),
                last_lap=p.laps[-1].time if p.laps else None,
                last_lap_color=last_lap_color(p, fastest),
                last_lap_manual=p.laps[-1].manual if p.laps else False,
                best_lap=best.time if best else None,
                best_lap_purple=fastest is not None and fastest.car_id == p.car_id,
                gap=gaps[i][0],
                interval=gaps[i][1],
                jump_start=False,
                penalty_s=0.0,
                finished=p.finished,
                dnf=p.dnf,
            )
        )

    if time_zero is None:
        time_left = settings.duration_s
    else:
        reference = ended_at if ended_at is not None else now
        time_left = max(0.0, time_zero - reference)

    return SessionSnapshot(
        session_type=SessionType.QUALIFYING,
        status=status,
        clock=time_left,
        lights_on=0,
        current_lap=0,
        total_laps=None,
        time_left=time_left,
        final_lap=False,
        chequered=started_at is not None and status in (Status.OVERTIME, Status.FINISHED),
        fastest_lap=fastest,
        rows=tuple(rows),
    )


def _classification(progress: dict[str, CarProgress]) -> Classification:
    ordered = ranked(progress.values())
    gaps = _gaps(ordered)
    rows = []
    for i, p in enumerate(ordered):
        best = p.best_lap()
        rows.append(
            ClassificationRow(
                position=i + 1,
                car_id=p.car_id,
                laps=len(p.laps),
                total_time=None,
                best_lap=best.time if best else None,
                penalty_s=0.0,
                gap=gaps[i][0],
                status=ClassificationStatus.CLASSIFIED,
            )
        )
    pole = ordered[0] if ordered and ordered[0].best_lap() is not None else None
    return Classification(
        session_type=SessionType.QUALIFYING,
        rows=tuple(rows),
        winner_car_id=pole.car_id if pole else None,
        fastest_lap=fastest_lap(ordered),
    )
