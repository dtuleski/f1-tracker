"""Example-based tests for display formatting (BR-110)."""

import pytest

from race_engine import Gap
from race_engine.formatting import format_countdown, format_gap, format_lap_time, format_race_clock


@pytest.mark.parametrize(
    "seconds, text",
    [(12.388, "12.388"), (12.3884, "12.388"), (12.3885, "12.389"), (62.345, "1:02.345"), (None, ""), (0.0, "0.000")],
)
def test_lap_time(seconds, text):
    assert format_lap_time(seconds) == text


@pytest.mark.parametrize(
    "gap, text",
    [
        (Gap.leader(), "LEADER"),
        (Gap.of_time(0.452), "+0.452"),
        (Gap.of_laps(1), "+1 LAP"),
        (Gap.of_laps(2), "+2 LAPS"),
        (None, ""),
    ],
)
def test_gap(gap, text):
    assert format_gap(gap) == text


def test_race_clock():
    assert format_race_clock(35.9) == "0:35.900"
    assert format_race_clock(125.0) == "2:05.000"


def test_countdown_rounds_up():
    assert format_countdown(180.0) == "3:00"
    assert format_countdown(0.2) == "0:01"
    assert format_countdown(0.0) == "0:00"
