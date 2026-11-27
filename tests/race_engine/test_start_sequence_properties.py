"""Property-based tests for start light timing (TP-13)."""

import random

from hypothesis import given
from hypothesis import strategies as st

from race_engine import lights_on_at, plan_start


@given(st.floats(min_value=0, max_value=1e6, allow_nan=False), st.integers(0, 2**32 - 1))
def test_lights_out_between_4_2_and_7_seconds(t0, seed):
    plan = plan_start(t0, random.Random(seed))
    assert t0 + 4.2 - 1e-6 <= plan.lights_out_time <= t0 + 7.0 + 1e-6
    assert len(plan.light_times) == 5
    assert all(b > a for a, b in zip(plan.light_times, plan.light_times[1:]))


@given(st.floats(min_value=0, max_value=1e6, allow_nan=False), st.floats(min_value=0, max_value=20, allow_nan=False))
def test_lights_only_count_up_to_five(t0, dt):
    assert 1 <= lights_on_at(t0, t0 + dt) <= 5
