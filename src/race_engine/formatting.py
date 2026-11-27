"""Display formatting for times and gaps (BR-110).

Values are rounded to the nearest millisecond for display only.
"""

from __future__ import annotations

import math
from typing import Optional

from .models import Gap, GapKind


def _ms(seconds: float) -> int:
    return int(math.floor(seconds * 1000 + 0.5))


def format_lap_time(seconds: Optional[float]) -> str:
    """12.388 or 1:02.345. Empty for no time."""
    if seconds is None:
        return ""
    ms = _ms(seconds)
    minutes, rest = divmod(ms, 60_000)
    secs, millis = divmod(rest, 1000)
    if minutes:
        return f"{minutes}:{secs:02d}.{millis:03d}"
    return f"{secs}.{millis:03d}"


def format_gap(gap: Optional[Gap]) -> str:
    """LEADER, +0.452, +1 LAP, +2 LAPS. Empty for no gap."""
    if gap is None:
        return ""
    if gap.kind is GapKind.LEADER:
        return "LEADER"
    if gap.kind is GapKind.LAPS:
        laps = gap.laps or 0
        return f"+{laps} LAP" if laps == 1 else f"+{laps} LAPS"
    return "+" + format_lap_time(gap.seconds or 0.0)


def format_race_clock(seconds: float) -> str:
    """Race clock as m:ss.sss, for example 0:35.900."""
    ms = max(0, _ms(seconds))
    minutes, rest = divmod(ms, 60_000)
    secs, millis = divmod(rest, 1000)
    return f"{minutes}:{secs:02d}.{millis:03d}"


def format_countdown(seconds: Optional[float]) -> str:
    """Qualifying countdown as m:ss, rounded up so 0:00 means time is up."""
    if seconds is None:
        return ""
    whole = max(0, math.ceil(seconds - 1e-9))
    minutes, secs = divmod(whole, 60)
    return f"{minutes}:{secs:02d}"
