"""Example-based tests for start light timing (BR-21, BR-22)."""

import random

import pytest

from race_engine import lights_on_at, plan_start


def test_five_lights_one_per_second():
    plan = plan_start(10.0, random.Random(1))
    assert plan.light_times == (10.0, 11.0, 12.0, 13.0, 14.0)


def test_lights_out_after_random_hold():
    plan = plan_start(0.0, random.Random(1))
    assert 0.2 <= plan.hold_s <= 3.0
    assert plan.lights_out_time == pytest.approx(4.0 + plan.hold_s)


def test_same_seed_same_hold():
    assert plan_start(0.0, random.Random(7)).hold_s == plan_start(0.0, random.Random(7)).hold_s


@pytest.mark.parametrize("t, expected", [(-1.0, 0), (0.0, 1), (0.99, 1), (1.0, 2), (4.0, 5), (9.0, 5)])
def test_lights_on_at(t, expected):
    assert lights_on_at(0.0, t) == expected
