"""Example-based tests for qualifying (US-7, BR-90 to BR-100)."""

import pytest
from engine_helpers import qualifying, row

from race_engine import EngineError, GapKind, Status


def test_first_crossing_starts_timed_lap_without_a_time():
    q = qualifying()
    q.start_qualifying(0.0)
    q.crossing("nor", 5.0)
    r = row(q, "nor")
    assert r.laps == 0 and r.last_lap is None


def test_next_crossings_record_laps_and_best_updates():
    q = qualifying()
    q.start_qualifying(0.0)
    q.crossing("nor", 5.0)
    q.crossing("nor", 17.0)
    assert row(q, "nor").best_lap == pytest.approx(12.0)
    q.crossing("nor", 28.5)
    assert row(q, "nor").best_lap == pytest.approx(11.5)
    q.crossing("nor", 41.0)
    assert row(q, "nor").best_lap == pytest.approx(11.5)


def test_tie_goes_to_car_that_set_it_first():
    q = qualifying(car_ids=("pia", "nor"))
    q.start_qualifying(0.0)
    q.crossing("nor", 8.0)
    q.crossing("pia", 13.0)
    q.crossing("nor", 20.0)  # NOR 12.0 set at 20
    q.crossing("pia", 25.0)  # PIA 12.0 set at 25
    assert [r.car_id for r in q.snapshot().rows] == ["nor", "pia"]


def test_lap_in_progress_at_time_zero_counts_and_ends_car_session():
    q = qualifying(duration=180.0)
    q.start_qualifying(0.0)
    q.crossing("nor", 163.0)
    q.crossing("nor", 175.0)  # 12.0
    q.tick(181.0)
    assert q.status is Status.OVERTIME
    assert q.snapshot(181.0).chequered
    q.crossing("nor", 186.5)  # 11.5, after time zero
    r = row(q, "nor")
    assert r.best_lap == pytest.approx(11.5)
    assert r.finished


def test_car_without_lap_in_progress_just_finishes_after_zero():
    q = qualifying(duration=60.0)
    q.start_qualifying(0.0)
    q.crossing("pia", 70.0)
    r = row(q, "pia")
    assert r.finished and r.laps == 0


def test_session_ends_when_every_car_crossed_after_zero():
    q = qualifying(duration=60.0)
    q.start_qualifying(0.0)
    q.crossing("nor", 40.0)
    q.crossing("pia", 41.0)
    q.crossing("nor", 62.0)
    assert q.status is Status.OVERTIME
    q.crossing("pia", 63.0)
    assert q.status is Status.FINISHED


def test_end_session_ends_qualifying():
    q = qualifying()
    q.start_qualifying(0.0)
    q.end_session(30.0)
    assert q.is_finished()


def test_car_without_time_is_last_in_settings_order():
    q = qualifying(car_ids=("ver", "nor", "pia"))
    q.start_qualifying(0.0)
    q.crossing("pia", 5.0)
    q.crossing("pia", 17.0)
    q.end_session(30.0)
    order = [r.car_id for r in q.classification().rows]
    assert order == ["pia", "ver", "nor"]
    assert q.classification().winner_car_id == "pia"


def test_gaps_to_pole():
    q = qualifying()
    q.start_qualifying(0.0)
    q.crossing("nor", 5.0)
    q.crossing("pia", 6.0)
    q.crossing("nor", 17.0)  # 12.0
    q.crossing("pia", 18.4)  # 12.4
    rows = q.snapshot().rows
    assert rows[0].gap.kind is GapKind.LEADER
    assert rows[1].gap.seconds == pytest.approx(0.4)


def test_countdown():
    q = qualifying(duration=180.0)
    assert q.snapshot(0.0).time_left == 180.0
    q.start_qualifying(10.0)
    assert q.snapshot(70.0).time_left == pytest.approx(120.0)
    assert q.snapshot(500.0).time_left == 0.0


def test_hand_added_lap_does_not_count_for_ranking():
    q = qualifying()
    q.start_qualifying(0.0)
    q.crossing("nor", 5.0)
    q.add_lap("nor", 10.5)  # 5.5 s "lap" from a button press
    assert row(q, "nor").best_lap is None


def test_retired_car_keeps_its_times():
    q = qualifying()
    q.start_qualifying(0.0)
    q.crossing("nor", 5.0)
    q.crossing("nor", 16.0)
    q.mark_dnf("nor", 20.0)
    r = row(q, "nor")
    assert r.dnf and r.best_lap == pytest.approx(11.0)
    assert q.snapshot().rows[0].car_id == "nor"


def test_lights_commands_are_rejected_in_qualifying():
    q = qualifying()
    with pytest.raises(EngineError):
        q.start_sequence_began(0.0)
