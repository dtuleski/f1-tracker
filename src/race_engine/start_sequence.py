"""F1 start light timing (component C2, BR-21 and BR-22).

This module only plans the timing. The real-time timer that switches the
lights on screen lives in the app's Session Service.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

LIGHT_COUNT = 5
LIGHT_INTERVAL_S = 1.0
MIN_HOLD_S = 0.2
MAX_HOLD_S = 3.0


@dataclass(frozen=True)
class StartPlan:
    started_at: float
    light_times: tuple[float, ...]
    hold_s: float

    @property
    def lights_out_time(self) -> float:
        return self.light_times[-1] + self.hold_s


def plan_start(t0: float, rng: random.Random | None = None) -> StartPlan:
    """Light k (1 to 5) comes on at t0 + (k - 1); lights go out after a random hold."""
    rng = rng or random.Random()
    hold = rng.uniform(MIN_HOLD_S, MAX_HOLD_S)
    light_times = tuple(t0 + k * LIGHT_INTERVAL_S for k in range(LIGHT_COUNT))
    return StartPlan(started_at=t0, light_times=light_times, hold_s=hold)


def lights_on_at(t0: float, t: float) -> int:
    """Number of red lights on at time t, for a sequence that began at t0."""
    if t < t0:
        return 0
    return min(LIGHT_COUNT, int(math.floor((t - t0) / LIGHT_INTERVAL_S)) + 1)
