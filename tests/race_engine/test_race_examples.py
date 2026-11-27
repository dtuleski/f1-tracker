"""Example-based tests for race rules (US-10 to US-15, BR-20 to BR-83)."""

import pytest
from engine_helpers import CARS, race, racing, row, started_race

from race_engine import ClassificationStatus, EngineError, GapKind, LapColor, Origin, Status
from race_engine.formatting import format_gap

# ----- Worked example (business-logic-model.md section 5) -------------------


def test_worked_example():
    e = race(laps=3)
    e.start_sequence_began(100.0)
    e.crossing("pia", 103.5)
    e.lights_out(105.9)
    e.crossing("nor", 106.3)
    e.crossing("pia", 117.9)
    e.crossing("nor", 118.4)
    assert row(e, "nor").gap.seconds == pytest.approx(0.5)
    e.crossing("pia", 130.1)
    e.crossing("nor", 130.0)  # arrives late, earlier time
    snap = e.snapshot()
    assert [r.car_id for r in snap.rows] == ["nor", "pia"]
    assert snap.rows[0].last_lap == pytest.approx(11.6)
    assert snap.rows[0].last_lap_color is LapColor.PURPLE
    assert snap.rows[1].gap.seconds == pytest.approx(0.1)
    assert snap.final_lap
    e.crossing("nor", 141.8)
    assert e.snapshot().chequered
    e.crossing("pia", 142.0)
    assert e.status is Status.FINISHED
    c = e.classification()
    assert [r.car_id for r in c.rows] == ["nor", "pia"]
    assert c.rows[0].total_time == pytest.approx(35.9)
    assert c.rows[1].total_time == pytest.approx(41.1)
    assert c.rows[1].gap.seconds == pytest.approx(5.2)
    assert c.fastest_lap.car_id == "nor"
    assert c.fastest_lap.time == pytest.approx(11.6)


# ----- Start (US-9, US-10) --------------------------------------------------


def test_crossings_before_the_sequence_are_ignored():
    e = race()
    e.crossing("nor", -10.0)
    e.start_sequence_began(0.0)
    assert not row(e, "nor").jump_start


def test_lights_count_up_one_per_second():
    e = race()
    e.start_sequence_began(10.0)
    assert e.snapshot(10.0).lights_on == 1
    assert e.snapshot(12.5).lights_on == 3
    assert e.snapshot(20.0).lights_on == 5


def test_lights_out_starts_the_clock():
    e = race()
    e.start_sequence_began(0.0)
    e.lights_out(5.5)
    snap = e.snapshot(7.0)
    assert snap.status is Status.RUNNING
    assert snap.lights_on == 0
    assert snap.clock == pytest.approx(1.5)


def test_jump_start_is_flagged_with_penalty_and_is_not_a_lap():
    e = race(penalty=5.0)
    e.start_sequence_began(0.0)
    e.crossing("pia", 2.0)
    r = row(e, "pia")
    assert r.jump_start and r.penalty_s == 5.0 and r.laps == 0


def test_jump_start_penalty_applied_once():
    e = race(penalty=5.0)
    e.start_sequence_began(0.0)
    e.crossing("pia", 2.0)
    e.crossing("pia", 3.0)
    assert row(e, "pia").penalty_s == 5.0


def test_jump_started_car_completes_lap_1_at_its_first_crossing_after_lights_out():
    e = race()
    e.start_sequence_began(0.0)
    e.crossing("pia", 4.0)
    e.lights_out(5.0)
    e.crossing("pia", 17.0)
    r = row(e, "pia")
    assert r.laps == 1
    assert r.last_lap == pytest.approx(12.0)


def test_penalty_drops_car_behind_in_final_classification():
    e = race(laps=1, penalty=5.0)
    e.start_sequence_began(0.0)
    e.crossing("pia", 3.0)  # jump start
    e.lights_out(5.0)
    e.crossing("nor", 5.3)  # start crossing
    e.crossing("pia", 17.0)  # lap 1 for PIA: 12.0
    e.crossing("nor", 20.0)  # 3 s behind on the road
    assert e.is_finished()
    assert e.snapshot().rows[0].car_id == "pia"  # on the road
    c = e.classification()
    assert [r.car_id for r in c.rows] == ["nor", "pia"]
    assert c.winner_car_id == "nor"
    assert c.rows[1].penalty_s == 5.0
    assert c.rows[1].gap.seconds == pytest.approx(2.0)


def test_no_jump_start_means_no_penalties():
    e = racing(started_race())
    assert all(r.penalty_s == 0.0 and not r.jump_start for r in e.snapshot().rows)


def test_abort_clears_jump_starts():
    e = race()
    e.start_sequence_began(0.0)
    e.crossing("pia", 2.0)
    e.abort_sequence(3.0)
    assert e.status is Status.READY
    assert not row(e, "pia").jump_start


# ----- Laps (US-11) ---------------------------------------------------------


def test_start_crossing_is_not_a_lap_then_laps_are_timed_from_lights_out():
    e = started_race(lights_out_at=0.0)
    e.crossing("nor", 0.4)
    assert row(e, "nor").laps == 0
    e.crossing("nor", 12.512)
    r = row(e, "nor")
    assert r.laps == 1 and r.last_lap == pytest.approx(12.512)
    e.crossing("nor", 24.9)
    r = row(e, "nor")
    assert r.laps == 2 and r.last_lap == pytest.approx(12.388)


def test_side_by_side_cars_each_get_their_lap():
    e = racing(started_race())
    e.crossing("nor", 12.0)
    e.crossing("pia", 12.0)
    assert row(e, "nor").laps == 1 and row(e, "pia").laps == 1


def test_crossing_under_minimum_lap_time_is_ignored():
    e = racing(started_race(min_lap=5.0))
    e.crossing("nor", 12.5)
    e.crossing("nor", 14.0)
    assert row(e, "nor").laps == 1
    assert any(reason == "under minimum lap time" for _, reason in e.ignored())


# ----- Tower (US-12) --------------------------------------------------------


def test_before_any_crossing_tower_shows_grid_order():
    e = started_race(grid=("pia", "nor"))
    assert [r.car_id for r in e.snapshot().rows] == ["pia", "nor"]


def test_equal_laps_car_that_crossed_first_is_ahead():
    e = racing(started_race())
    e.crossing("pia", 12.0)
    e.crossing("nor", 12.4)
    rows = e.snapshot().rows
    assert [r.car_id for r in rows] == ["pia", "nor"]
    assert rows[0].gap.kind is GapKind.LEADER
    assert rows[1].gap.seconds == pytest.approx(0.4)
    assert rows[1].interval.seconds == pytest.approx(0.4)


def test_lapped_car_shows_plus_one_lap():
    e = racing(started_race())
    for k in range(1, 6):
        e.crossing("nor", 10.0 * k)
    for t in (12.5, 25.0, 37.5, 50.5):
        e.crossing("pia", t)
    assert format_gap(row(e, "pia").gap) == "+1 LAP"


def test_purple_and_green_laps():
    e = racing(started_race())
    e.crossing("nor", 12.0)  # NOR 12.0
    e.crossing("pia", 12.5)  # PIA 12.5
    e.crossing("nor", 24.2)  # NOR 12.2
    e.crossing("pia", 24.8)  # PIA 12.3, personal best
    assert row(e, "nor").last_lap_color is LapColor.NONE
    assert row(e, "nor").best_lap_purple
    assert row(e, "pia").last_lap_color is LapColor.GREEN
    e.crossing("pia", 36.6)  # PIA 11.8, fastest
    assert row(e, "pia").last_lap_color is LapColor.PURPLE
    assert row(e, "pia").best_lap_purple
    assert not row(e, "nor").best_lap_purple


# ----- Final lap and finish (US-13) -----------------------------------------


def _ten_lap_race():
    e = racing(started_race(car_ids=("nor", "pia", "ver"), laps=10))
    for k in range(1, 10):
        e.crossing("nor", 10.0 * k)
        e.crossing("pia", 10.5 * k)
    for t in (24.0, 48.0, 72.0, 96.0):
        e.crossing("ver", t)
    return e


def test_final_lap_banner_when_leader_starts_last_lap():
    e = _ten_lap_race()
    snap = e.snapshot()
    assert snap.final_lap
    assert snap.current_lap == 10


def test_chequered_flag_then_others_finish_at_next_crossing():
    e = _ten_lap_race()
    e.crossing("nor", 100.0)
    snap = e.snapshot()
    assert snap.chequered and not snap.final_lap
    assert e.status is Status.CHEQUERED
    assert snap.rows[0].car_id == "nor" and snap.rows[0].finished
    e.crossing("pia", 105.0)
    assert row(e, "pia").finished and row(e, "pia").laps == 10
    e.crossing("ver", 120.0)  # five laps down, still finished
    assert row(e, "ver").finished and row(e, "ver").laps == 5
    assert e.status is Status.FINISHED
    assert format_gap(e.classification().rows[2].gap) == "+5 LAPS"


def test_finished_car_crossing_again_changes_nothing():
    e = _ten_lap_race()
    e.crossing("nor", 100.0)
    before = row(e, "nor")
    e.crossing("nor", 110.0)
    assert row(e, "nor") == before


def test_one_lap_race_shows_final_lap_from_lights_out():
    e = started_race(laps=1)
    assert e.snapshot().final_lap


# ----- Corrections and DNF (US-14) ------------------------------------------


def test_add_lap_moves_car_up():
    e = racing(started_race())
    e.crossing("nor", 12.0)
    e.crossing("pia", 12.5)
    e.add_lap("pia", 25.0)  # the camera missed PIA's lap 2; added by hand
    rows = e.snapshot().rows
    assert rows[0].car_id == "pia" and rows[0].laps == 2
    assert rows[0].last_lap_manual


def test_remove_last_lap_undoes_a_double_count():
    e = racing(started_race())
    e.crossing("nor", 12.0)
    e.crossing("nor", 18.0)  # false second count, over the minimum
    assert row(e, "nor").laps == 2
    e.remove_last_lap("nor")
    assert row(e, "nor").laps == 1
    e.crossing("nor", 24.0)
    assert row(e, "nor").laps == 2
    assert row(e, "nor").last_lap == pytest.approx(12.0)


def test_remove_lap_with_zero_laps_does_nothing():
    e = racing(started_race())
    before = e.snapshot()
    assert e.remove_last_lap("nor") is None
    assert e.snapshot() == before


def test_manual_laps_never_count_for_fastest_lap():
    e = racing(started_race())
    e.crossing("nor", 12.0)
    e.add_lap("nor", 17.1)  # 5.1 s "lap" from a late press
    e.crossing("nor", 29.0)  # next lap starts at a manual crossing
    r = row(e, "nor")
    assert r.best_lap == pytest.approx(12.0)
    assert e.snapshot().fastest_lap.time == pytest.approx(12.0)
    laps = e.laps("nor")
    assert [lap.eligible for lap in laps] == [True, False, False]


def test_add_lap_before_lights_out_is_rejected():
    e = race()
    with pytest.raises(EngineError):
        e.add_lap("nor", 1.0)


def test_removing_the_winning_lap_withdraws_the_chequered_flag():
    e = racing(started_race(laps=2))
    e.crossing("nor", 12.0)
    e.crossing("nor", 24.0)
    assert e.snapshot().chequered
    e.remove_last_lap("nor")
    assert not e.snapshot().chequered
    assert e.status is Status.RUNNING


def test_dnf_goes_to_bottom_and_race_does_not_wait():
    e = racing(started_race(laps=2))
    e.crossing("pia", 12.0)
    e.mark_dnf("pia", 15.0)
    assert e.snapshot().rows[-1].car_id == "pia"
    assert row(e, "pia").dnf
    e.crossing("nor", 12.5)
    e.crossing("nor", 25.0)
    assert e.status is Status.FINISHED
    c = e.classification()
    assert c.rows[-1].car_id == "pia" and c.rows[-1].status is ClassificationStatus.DNF
    assert c.winner_car_id == "nor"


def test_end_race_shows_current_order():
    e = racing(started_race())
    e.crossing("pia", 12.0)
    e.crossing("nor", 12.6)
    e.end_session(14.0)
    assert e.status is Status.FINISHED
    c = e.classification()
    assert [r.car_id for r in c.rows] == ["pia", "nor"]
    assert c.rows[1].gap.seconds == pytest.approx(0.6)


# ----- Results (US-15) ------------------------------------------------------


def test_results_show_winner_gaps_penalties_dnf_and_fastest_lap():
    e = race(car_ids=("nor", "pia", "ver"), laps=2, penalty=5.0)
    e.start_sequence_began(0.0)
    e.crossing("ver", 3.0)  # jump
    e.lights_out(5.0)
    e.crossing("nor", 5.3)
    e.crossing("pia", 5.5)
    e.crossing("ver", 16.0)  # VER lap 1: 11.0
    e.crossing("nor", 17.0)
    e.crossing("pia", 17.5)
    e.mark_dnf("pia", 20.0)
    e.crossing("ver", 27.5)  # VER lap 2: 11.5, total 22.5 + 5
    e.crossing("nor", 29.5)  # NOR total 24.5
    assert e.is_finished()
    c = e.classification()
    assert [r.car_id for r in c.rows] == ["nor", "ver", "pia"]
    assert c.winner_car_id == "nor"
    assert c.rows[1].penalty_s == 5.0
    assert c.rows[1].total_time == pytest.approx(27.5)
    assert c.rows[1].gap.seconds == pytest.approx(3.0)
    assert c.rows[2].status is ClassificationStatus.DNF
    assert c.fastest_lap.car_id == "ver"
    assert c.fastest_lap.time == pytest.approx(11.0)


# ----- Errors and end of session (BR-04 to BR-06, BR-74) --------------------


def test_unknown_car_is_rejected():
    e = started_race()
    with pytest.raises(EngineError):
        e.crossing("had", 3.0)


def test_lights_out_before_sequence_is_rejected():
    e = race()
    with pytest.raises(EngineError):
        e.lights_out(1.0)


def test_ending_before_lights_out_cancels_the_race():
    e = race()
    e.start_sequence_began(0.0)
    e.end_session(2.0)
    assert e.is_cancelled()
    with pytest.raises(EngineError):
        e.to_result("2026-11-27T10:00:00")


def test_events_after_finish_are_ignored():
    e = racing(started_race(laps=1))
    e.crossing("nor", 12.0)
    e.crossing("pia", 12.5)
    assert e.is_finished()
    before = (e.snapshot(100.0), e.classification())
    assert e.crossing("pia", 30.0) is None
    assert e.add_lap("nor", 31.0) is None
    assert e.remove_last_lap("nor") is None
    assert e.mark_dnf("pia", 32.0) is None
    assert e.end_session(33.0) is None
    assert (e.snapshot(100.0), e.classification()) == before


def test_manual_origin_crossing_is_recorded_as_manual():
    e = racing(started_race())
    ev = e.add_lap("nor", 12.0)
    assert ev.origin is Origin.MANUAL


def test_all_cars_dnf_finishes_race():
    e = racing(started_race())
    e.mark_dnf("nor", 3.0)
    e.mark_dnf("pia", 4.0)
    assert e.is_finished()
    assert e.classification().winner_car_id is None


def test_cars_list_follows_settings():
    e = race(car_ids=("pia", "nor"))
    assert [c.id for c in e.cars] == ["pia", "nor"]
    assert len(CARS) == 4
