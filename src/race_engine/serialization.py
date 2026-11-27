"""Conversion of domain types to and from plain JSON data.

Floats are kept as Python floats; ``json`` writes them with full precision,
so reading a file back gives exactly the saved values (BR-121).
"""

from __future__ import annotations

from typing import Any, Optional

from .models import (
    Car,
    Classification,
    ClassificationRow,
    ClassificationStatus,
    Event,
    EventKind,
    FastestLap,
    Gap,
    GapKind,
    Lap,
    Origin,
    QualifyingSettings,
    RaceSettings,
    SessionResult,
    SessionType,
    Settings,
)

FORMAT_VERSION = 1


def car_to_dict(car: Car) -> dict[str, Any]:
    return {
        "id": car.id,
        "number": car.number,
        "driver_name": car.driver_name,
        "driver_code": car.driver_code,
        "team": car.team,
        "team_color": car.team_color,
        "tag_id": car.tag_id,
    }


def car_from_dict(d: dict[str, Any]) -> Car:
    return Car(
        id=str(d["id"]),
        number=int(d["number"]),
        driver_name=str(d["driver_name"]),
        driver_code=str(d["driver_code"]),
        team=str(d["team"]),
        team_color=str(d["team_color"]),
        tag_id=int(d["tag_id"]),
    )


def settings_to_dict(settings: Settings) -> dict[str, Any]:
    if isinstance(settings, RaceSettings):
        return {
            "type": "race",
            "car_ids": list(settings.car_ids),
            "grid_order": list(settings.grid_order),
            "laps": settings.laps,
            "jump_start_penalty_s": settings.jump_start_penalty_s,
            "min_lap_time_s": settings.min_lap_time_s,
        }
    return {
        "type": "qualifying",
        "car_ids": list(settings.car_ids),
        "duration_s": settings.duration_s,
        "min_lap_time_s": settings.min_lap_time_s,
    }


def settings_from_dict(d: dict[str, Any]) -> Settings:
    if d["type"] == "race":
        return RaceSettings(
            car_ids=tuple(d["car_ids"]),
            grid_order=tuple(d["grid_order"]),
            laps=int(d["laps"]),
            jump_start_penalty_s=float(d["jump_start_penalty_s"]),
            min_lap_time_s=float(d["min_lap_time_s"]),
        )
    return QualifyingSettings(
        car_ids=tuple(d["car_ids"]),
        duration_s=float(d["duration_s"]),
        min_lap_time_s=float(d["min_lap_time_s"]),
    )


def event_to_dict(e: Event) -> dict[str, Any]:
    return {
        "seq": e.seq,
        "kind": e.kind.value,
        "time": e.time,
        "car_id": e.car_id,
        "origin": e.origin.value if e.origin else None,
        "target_seq": e.target_seq,
    }


def event_from_dict(d: dict[str, Any]) -> Event:
    return Event(
        seq=int(d["seq"]),
        kind=EventKind(d["kind"]),
        time=float(d["time"]),
        car_id=d.get("car_id"),
        origin=Origin(d["origin"]) if d.get("origin") else None,
        target_seq=d.get("target_seq"),
    )


def lap_to_dict(lap: Lap) -> dict[str, Any]:
    return {
        "number": lap.number,
        "start_time": lap.start_time,
        "end_time": lap.end_time,
        "eligible": lap.eligible,
        "manual": lap.manual,
    }


def lap_from_dict(d: dict[str, Any]) -> Lap:
    return Lap(
        number=int(d["number"]),
        start_time=float(d["start_time"]),
        end_time=float(d["end_time"]),
        eligible=bool(d["eligible"]),
        manual=bool(d["manual"]),
    )


def gap_to_dict(gap: Optional[Gap]) -> Optional[dict[str, Any]]:
    if gap is None:
        return None
    return {"kind": gap.kind.value, "seconds": gap.seconds, "laps": gap.laps}


def gap_from_dict(d: Optional[dict[str, Any]]) -> Optional[Gap]:
    if d is None:
        return None
    return Gap(
        kind=GapKind(d["kind"]),
        seconds=None if d.get("seconds") is None else float(d["seconds"]),
        laps=None if d.get("laps") is None else int(d["laps"]),
    )


def fastest_to_dict(f: Optional[FastestLap]) -> Optional[dict[str, Any]]:
    if f is None:
        return None
    return {"car_id": f.car_id, "time": f.time, "lap_number": f.lap_number}


def fastest_from_dict(d: Optional[dict[str, Any]]) -> Optional[FastestLap]:
    if d is None:
        return None
    return FastestLap(car_id=str(d["car_id"]), time=float(d["time"]), lap_number=int(d["lap_number"]))


def _opt_float(v: Any) -> Optional[float]:
    return None if v is None else float(v)


def classification_to_dict(c: Optional[Classification]) -> Optional[dict[str, Any]]:
    if c is None:
        return None
    return {
        "session_type": c.session_type.value,
        "winner_car_id": c.winner_car_id,
        "fastest_lap": fastest_to_dict(c.fastest_lap),
        "rows": [
            {
                "position": r.position,
                "car_id": r.car_id,
                "laps": r.laps,
                "total_time": r.total_time,
                "best_lap": r.best_lap,
                "penalty_s": r.penalty_s,
                "gap": gap_to_dict(r.gap),
                "status": r.status.value,
            }
            for r in c.rows
        ],
    }


def classification_from_dict(d: Optional[dict[str, Any]]) -> Optional[Classification]:
    if d is None:
        return None
    return Classification(
        session_type=SessionType(d["session_type"]),
        winner_car_id=d.get("winner_car_id"),
        fastest_lap=fastest_from_dict(d.get("fastest_lap")),
        rows=tuple(
            ClassificationRow(
                position=int(r["position"]),
                car_id=str(r["car_id"]),
                laps=int(r["laps"]),
                total_time=_opt_float(r.get("total_time")),
                best_lap=_opt_float(r.get("best_lap")),
                penalty_s=float(r["penalty_s"]),
                gap=gap_from_dict(r.get("gap")),
                status=ClassificationStatus(r["status"]),
            )
            for r in d["rows"]
        ),
    )


def result_to_dict(result: SessionResult) -> dict[str, Any]:
    return {
        "format_version": FORMAT_VERSION,
        "started_at": result.started_at,
        "session_type": result.session_type.value,
        "settings": settings_to_dict(result.settings),
        "cars": [car_to_dict(c) for c in result.cars],
        "events": [event_to_dict(e) for e in result.events],
        "laps_per_car": {car_id: [lap_to_dict(lap) for lap in laps] for car_id, laps in result.laps_per_car.items()},
        "penalties": dict(result.penalties),
        "dnfs": list(result.dnfs),
        "classification": classification_to_dict(result.classification),
    }


def result_from_dict(d: dict[str, Any]) -> SessionResult:
    return SessionResult(
        started_at=str(d["started_at"]),
        session_type=SessionType(d["session_type"]),
        settings=settings_from_dict(d["settings"]),
        cars=tuple(car_from_dict(c) for c in d["cars"]),
        events=tuple(event_from_dict(e) for e in d["events"]),
        laps_per_car={car_id: tuple(lap_from_dict(lap) for lap in laps) for car_id, laps in d["laps_per_car"].items()},
        penalties={car_id: float(p) for car_id, p in d["penalties"].items()},
        dnfs=tuple(d["dnfs"]),
        classification=classification_from_dict(d.get("classification")),
    )
