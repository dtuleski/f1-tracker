"""Turns engine snapshots into plain JSON for the web page.

The page holds no race logic: every text it shows (times, gaps, banners) is
prepared here.
"""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

from race_engine import (
    Car,
    Classification,
    ClassificationStatus,
    FastestLap,
    Lap,
    RaceEngine,
    SessionSnapshot,
    SessionType,
    Status,
)
from race_engine.formatting import format_countdown, format_gap, format_lap_time, format_race_clock


def _car_info(car: Car) -> dict[str, Any]:
    return {
        "car_id": car.id,
        "number": car.number,
        "code": car.driver_code,
        "name": car.driver_name,
        "team": car.team,
        "color": car.team_color,
    }


def _penalty_text(penalty_s: float) -> str:
    return f"+{penalty_s:g}s" if penalty_s > 0 else ""


def _fastest(fastest: Optional[FastestLap], cars: Mapping[str, Car]) -> Optional[dict[str, Any]]:
    if fastest is None:
        return None
    car = cars[fastest.car_id]
    return {**_car_info(car), "time": format_lap_time(fastest.time), "lap": fastest.lap_number}


def lap_speed_kmh(lap: Optional[Lap], track_length_m: float) -> Optional[float]:
    """SP-02: average speed over one lap. A lap added by hand has no real time, so no speed."""
    if lap is None or lap.manual or lap.time <= 0 or track_length_m <= 0:
        return None
    return track_length_m / lap.time * 3.6


def lap_speeds(laps: Sequence[Lap], track_length_m: float) -> tuple[Optional[float], Optional[float]]:
    """(speed of the last lap, speed of the fastest timed lap)."""
    speeds = [v for v in (lap_speed_kmh(lap, track_length_m) for lap in laps) if v is not None]
    last = lap_speed_kmh(laps[-1], track_length_m) if laps else None
    return last, (max(speeds) if speeds else None)


def _speed_text(speed: Optional[float]) -> str:
    return "" if speed is None else f"{speed:.1f}"


def snapshot_view(
    snap: SessionSnapshot,
    cars: Mapping[str, Car],
    slots: Mapping[str, int],
    speeds: Optional[Mapping[str, tuple[Optional[float], Optional[float]]]] = None,
) -> dict[str, Any]:
    speeds = speeds or {}
    rows = []
    for r in snap.rows:
        rows.append(
            {
                **_car_info(cars[r.car_id]),
                "position": r.position,
                "slot": slots[r.car_id],
                "laps": r.laps,
                "last_lap": format_lap_time(r.last_lap),
                "last_lap_color": r.last_lap_color.value,
                "last_lap_manual": r.last_lap_manual,
                "best_lap": format_lap_time(r.best_lap),
                "best_lap_purple": r.best_lap_purple,
                "gap": format_gap(r.gap),
                "interval": format_gap(r.interval),
                "jump_start": r.jump_start,
                "penalty": _penalty_text(r.penalty_s),
                "finished": r.finished,
                "dnf": r.dnf,
                "lap_speed": _speed_text(speeds.get(r.car_id, (None, None))[0]),
            }
        )
    is_race = snap.session_type is SessionType.RACE
    return {
        "session_type": snap.session_type.value,
        "status": snap.status.value,
        "clock": format_race_clock(snap.clock) if is_race else format_countdown(snap.time_left),
        "lights_on": snap.lights_on,
        "lap_text": f"LAP {snap.current_lap}/{snap.total_laps}" if is_race else "",
        "final_lap": snap.final_lap,
        "chequered": snap.chequered,
        "fastest_lap": _fastest(snap.fastest_lap, cars),
        "rows": rows,
    }


def classification_view(
    c: Classification, cars: Mapping[str, Car], speeds: Optional[Mapping[str, tuple[Optional[float], Optional[float]]]] = None
) -> dict[str, Any]:
    speeds = speeds or {}
    rows = []
    for r in c.rows:
        rows.append(
            {
                **_car_info(cars[r.car_id]),
                "position": r.position,
                "laps": r.laps,
                "total_time": format_race_clock(r.total_time) if r.total_time is not None else "",
                "best_lap": format_lap_time(r.best_lap),
                "gap": "DNF" if r.status is ClassificationStatus.DNF else format_gap(r.gap),
                "penalty": _penalty_text(r.penalty_s),
                "dnf": r.status is ClassificationStatus.DNF,
                "best_speed": _speed_text(speeds.get(r.car_id, (None, None))[1]),
            }
        )
    winner = cars[c.winner_car_id] if c.winner_car_id else None
    return {
        "rows": rows,
        "winner": _car_info(winner) if winner else None,
        "fastest_lap": _fastest(c.fastest_lap, cars),
    }


def session_view(
    engine: RaceEngine,
    now: float,
    session_id: str,
    result_file: Optional[str] = None,
    track_length_m: float = 0.0,
) -> dict[str, Any]:
    cars = {c.id: c for c in engine.cars}
    slots = {c.id: i + 1 for i, c in enumerate(engine.cars)}
    snap = engine.snapshot(now)
    speeds = {c.id: lap_speeds(engine.laps(c.id), track_length_m) for c in engine.cars}
    view = snapshot_view(snap, cars, slots, speeds)
    view.update(
        {
            "session_id": session_id,
            "over": snap.status in (Status.FINISHED, Status.CANCELLED),
            "controls": [{"slot": slots[c.id], **_car_info(c)} for c in engine.cars],
            "track_length_m": track_length_m,
            "classification": classification_view(engine.classification(), cars, speeds)
            if snap.status is Status.FINISHED
            else None,
            "result_file": result_file,
        }
    )
    return view
