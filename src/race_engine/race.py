"""Race replay: rebuilds race standings from the event log.

Implements business rules BR-20 to BR-83 (see
aidlc-docs/construction/race-engine/functional-design/business-rules.md).
"""

from __future__ import annotations

import math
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
    RaceSettings,
    SessionSnapshot,
    SessionType,
    StandingRow,
    Status,
)
from .start_sequence import lights_on_at
from .state import CarProgress, SessionState, fastest_lap, last_lap_color, ordered_events


def replay_race(settings: RaceSettings, events: Iterable[Event], now: float) -> SessionState:
    progress = {car_id: CarProgress(car_id, i) for i, car_id in enumerate(settings.grid_order)}
    ignored: list[tuple[int, str]] = []
    status = Status.READY
    t0: Optional[float] = None
    t1: Optional[float] = None
    chequered_at: Optional[float] = None
    ended_at: Optional[float] = None

    for ev in ordered_events(events):
        if status in (Status.FINISHED, Status.CANCELLED):
            ignored.append((ev.seq, "session ended"))
            continue
        kind = ev.kind
        if kind is EventKind.SEQUENCE_STARTED:
            if status is Status.READY:
                status, t0 = Status.SEQUENCE, ev.time
        elif kind is EventKind.SEQUENCE_ABORTED:
            if status is Status.SEQUENCE:
                status, t0 = Status.READY, None
                for p in progress.values():
                    p.jump_start = False
                    p.start_crossed = False
                    p.last_counted = None
        elif kind is EventKind.LIGHTS_OUT:
            if status is Status.SEQUENCE:
                status, t1 = Status.RUNNING, ev.time
                for p in progress.values():
                    if p.jump_start:
                        # The car is already past the line; its lap 1 is timed and
                        # filtered from lights out.
                        p.last_counted = t1
        elif kind is EventKind.CROSSING:
            p = progress.get(ev.car_id or "")
            if p is None:
                ignored.append((ev.seq, "unknown car"))
                continue
            status, chequered_at = _crossing(ev, p, status, settings, t1, chequered_at, ignored)
        elif kind is EventKind.DNF:
            p = progress.get(ev.car_id or "")
            if p is not None and not p.finished and not p.dnf:
                p.dnf = True
        elif kind is EventKind.ENDED:
            status = Status.CANCELLED if status in (Status.READY, Status.SEQUENCE) else Status.FINISHED
            ended_at = ev.time

        if status in (Status.RUNNING, Status.CHEQUERED) and all(p.finished or p.dnf for p in progress.values()):
            status, ended_at = Status.FINISHED, ev.time

    snapshot = _snapshot(settings, progress, status, now, t0, t1, chequered_at, ended_at)
    classification = _classification(progress, t1, settings)
    return SessionState(
        status=status,
        progress=progress,
        snapshot=snapshot,
        classification=classification,
        ignored=ignored,
        sequence_started_at=t0,
        lights_out_at=t1,
        chequered_at=chequered_at,
        ended_at=ended_at,
    )


def _crossing(
    ev: Event,
    p: CarProgress,
    status: Status,
    settings: RaceSettings,
    t1: Optional[float],
    chequered_at: Optional[float],
    ignored: list[tuple[int, str]],
) -> tuple[Status, Optional[float]]:
    manual = ev.origin is Origin.MANUAL
    if status is Status.READY:
        ignored.append((ev.seq, "before start sequence"))
        return status, chequered_at
    if status is Status.SEQUENCE:
        if manual or p.jump_start:
            ignored.append((ev.seq, "during start sequence"))
        else:
            p.jump_start = True  # BR-25
            p.start_crossed = True
        return status, chequered_at

    # RUNNING or CHEQUERED
    if p.dnf:
        ignored.append((ev.seq, "car retired"))
        return status, chequered_at
    if p.finished:
        ignored.append((ev.seq, "car finished"))
        return status, chequered_at

    was_chequered = status is Status.CHEQUERED
    if not p.start_crossed:
        p.start_crossed = True
        if not manual:
            # BR-26: start crossing, not a lap.
            p.last_counted = ev.time
            p.last_counted_manual = False
            if was_chequered:
                p.finished = True
            return status, chequered_at
        # BR-40: a hand-added lap with no start crossing starts at lights out.
    elif not manual and p.last_counted is not None and ev.time - p.last_counted < settings.min_lap_time_s:
        ignored.append((ev.seq, "under minimum lap time"))
        return status, chequered_at

    assert t1 is not None
    start = t1 if not p.laps else p.laps[-1].end_time
    previous_manual = p.laps[-1].manual if p.laps else False
    p.laps.append(
        Lap(
            number=len(p.laps) + 1,
            start_time=start,
            end_time=ev.time,
            eligible=not manual and not previous_manual,  # BR-42
            manual=manual,
        )
    )
    p.lap_end_seqs.append(ev.seq)
    p.last_counted = ev.time
    p.last_counted_manual = manual

    if status is Status.RUNNING and len(p.laps) >= settings.laps:
        status, chequered_at = Status.CHEQUERED, ev.time  # BR-71
        p.finished = True
    elif was_chequered:
        p.finished = True  # BR-72
    return status, chequered_at


def _order_key(p: CarProgress) -> tuple:
    last = p.last_counted if p.last_counted is not None else math.inf
    return (1 if p.dnf else 0, -len(p.laps), last, p.order_index)


def _gap_at_line(car: CarProgress, reference: CarProgress) -> Optional[Gap]:
    """Gap of ``car`` to ``reference``, measured when ``car`` last crossed (BR-52)."""
    k = len(car.laps)
    if k == 0:
        return None
    crossed_at = car.laps[-1].end_time
    reference_laps_by_then = sum(1 for lap in reference.laps if lap.end_time <= crossed_at)
    if reference_laps_by_then - k >= 1:
        return Gap.of_laps(reference_laps_by_then - k)
    if len(reference.laps) < k:
        return Gap.of_time(0.0)
    return Gap.of_time(max(0.0, crossed_at - reference.laps[k - 1].end_time))


def _snapshot(
    settings: RaceSettings,
    progress: dict[str, CarProgress],
    status: Status,
    now: float,
    t0: Optional[float],
    t1: Optional[float],
    chequered_at: Optional[float],
    ended_at: Optional[float],
) -> SessionSnapshot:
    ordered = sorted(progress.values(), key=_order_key)
    fastest = fastest_lap(ordered)
    leader = ordered[0]
    rows = []
    for i, p in enumerate(ordered):
        if p.dnf:
            gap = interval = None
        elif i == 0:
            gap = Gap.leader() if p.laps else None
            interval = None
        else:
            gap = _gap_at_line(p, leader)
            interval = _gap_at_line(p, ordered[i - 1])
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
                gap=gap,
                interval=interval,
                jump_start=p.jump_start,
                penalty_s=settings.jump_start_penalty_s if p.jump_start else 0.0,
                finished=p.finished,
                dnf=p.dnf,
            )
        )

    if t1 is None:
        clock = 0.0
    elif ended_at is not None:
        clock = max(0.0, ended_at - t1)
    else:
        clock = max(0.0, now - t1)

    leaders = [p for p in ordered if not p.dnf]
    leader_laps = len(leaders[0].laps) if leaders else max(len(p.laps) for p in ordered)
    if t1 is None:
        current_lap = 0
    elif status is Status.RUNNING:
        current_lap = min(settings.laps, leader_laps + 1)
    else:
        current_lap = leader_laps

    return SessionSnapshot(
        session_type=SessionType.RACE,
        status=status,
        clock=clock,
        lights_on=lights_on_at(t0, now) if status is Status.SEQUENCE and t0 is not None else 0,
        current_lap=current_lap,
        total_laps=settings.laps,
        time_left=None,
        final_lap=status is Status.RUNNING and leader_laps == settings.laps - 1,  # BR-70
        chequered=chequered_at is not None,
        fastest_lap=fastest,
        rows=tuple(rows),
    )


def _classification(progress: dict[str, CarProgress], t1: Optional[float], settings: RaceSettings) -> Classification:
    """Final order with penalties applied (BR-80 to BR-83)."""

    def penalty(p: CarProgress) -> float:
        return settings.jump_start_penalty_s if p.jump_start else 0.0

    def total(p: CarProgress) -> Optional[float]:
        if not p.laps or t1 is None:
            return None
        return p.laps[-1].end_time - t1 + penalty(p)

    running = [p for p in progress.values() if not p.dnf]
    with_laps = sorted((p for p in running if p.laps), key=lambda p: (-len(p.laps), total(p), p.order_index))
    no_laps = sorted((p for p in running if not p.laps), key=lambda p: p.order_index)
    retired = sorted((p for p in progress.values() if p.dnf), key=_order_key)
    ordered = with_laps + no_laps + retired

    winner = with_laps[0] if with_laps else None
    rows = []
    for i, p in enumerate(ordered):
        if p.dnf:
            gap = None
            row_status = ClassificationStatus.DNF
        else:
            row_status = ClassificationStatus.CLASSIFIED
            if winner is None:
                gap = None
            elif p is winner:
                gap = Gap.leader()
            elif len(p.laps) == len(winner.laps):
                gap = Gap.of_time(total(p) - total(winner))  # type: ignore[operator]
            else:
                gap = Gap.of_laps(len(winner.laps) - len(p.laps))
        best = p.best_lap()
        rows.append(
            ClassificationRow(
                position=i + 1,
                car_id=p.car_id,
                laps=len(p.laps),
                total_time=total(p),
                best_lap=best.time if best else None,
                penalty_s=penalty(p),
                gap=gap,
                status=row_status,
            )
        )
    return Classification(
        session_type=SessionType.RACE,
        rows=tuple(rows),
        winner_car_id=winner.car_id if winner else None,
        fastest_lap=fastest_lap(progress.values()),
    )
