"""Property-based tests for the race engine (TP-02 to TP-12, TP-14).

See business-logic-model.md section 8.
"""

import math

from engine_strategies import apply_action, build, qualifying_scenarios, race_scenarios, run
from hypothesis import assume, given
from hypothesis import strategies as st

from race_engine import GapKind, LapColor, Status


def _invariants(engine):
    snap = engine.snapshot()
    rows = snap.rows
    n = len(engine.cars)

    # TP-03: positions are exactly 1..n, each car once.
    assert [r.position for r in rows] == list(range(1, n + 1))
    assert sorted(r.car_id for r in rows) == sorted(engine.settings.car_ids)

    # TP-09: gaps never negative; leader shows LEADER once it has laps.
    for r in rows:
        for g in (r.gap, r.interval):
            if g is not None and g.kind is GapKind.TIME:
                assert g.seconds >= 0
            if g is not None and g.kind is GapKind.LAPS:
                assert g.laps >= 1
    # Race leader: has laps. Qualifying pole: has a timed lap.
    leads = rows[0].laps > 0 if snap.session_type.value == "race" else rows[0].best_lap is not None
    if rows and leads and not rows[0].dnf:
        assert rows[0].gap.kind is GapKind.LEADER

    # TP-08: fastest lap is the minimum eligible lap; one purple holder; manual never purple.
    eligible = [lap.time for car in engine.cars for lap in engine.laps(car.id) if lap.eligible]
    if eligible:
        assert math.isclose(snap.fastest_lap.time, min(eligible), abs_tol=1e-9)
    else:
        assert snap.fastest_lap is None
    assert sum(1 for r in rows if r.best_lap_purple) <= 1
    for r in rows:
        if r.last_lap_manual:
            assert r.last_lap_color is LapColor.NONE


def _race_invariants(engine):
    _invariants(engine)
    rows = engine.snapshot().rows
    settings = engine.settings

    # TP-04: laps non-increasing down the tower; DNF at the bottom.
    seen_dnf = False
    for r in rows:
        if r.dnf:
            seen_dnf = True
        else:
            assert not seen_dnf
    racing = [r for r in rows if not r.dnf]
    assert all(a.laps >= b.laps for a, b in zip(racing, racing[1:]))
    for a, b in zip(racing, racing[1:]):
        if a.laps == b.laps and a.laps > 0:
            assert engine.laps(a.car_id)[-1].end_time <= engine.laps(b.car_id)[-1].end_time

    # TP-07: no car has more laps than the race.
    assert all(r.laps <= settings.laps for r in rows)

    # TP-06: every non-manual lap is at least the minimum lap time.
    for car in engine.cars:
        for lap in engine.laps(car.id):
            if not lap.manual:
                assert lap.time >= settings.min_lap_time_s - 1e-9


@given(race_scenarios())
def test_race_invariants_hold_after_every_command(scenario):
    run(scenario, check=_race_invariants)


@given(race_scenarios())
def test_lap_times_add_up_to_race_time(scenario):
    # TP-05
    engine = run(scenario)
    for car in engine.cars:
        laps = engine.laps(car.id)
        if laps:
            assert math.isclose(sum(lap.time for lap in laps), laps[-1].end_time - scenario.lights_out, abs_tol=1e-6)


@given(race_scenarios(end=True))
def test_penalty_added_once_to_classified_total(scenario):
    # TP-10
    engine = run(scenario)
    engine.end_session(scenario.last_time + 100)
    rows = {r.car_id: r for r in engine.snapshot().rows}
    for c in engine.classification().rows:
        laps = engine.laps(c.car_id)
        if not laps:
            continue
        raw = laps[-1].end_time - scenario.lights_out
        expected_penalty = engine.settings.jump_start_penalty_s if rows[c.car_id].jump_start else 0.0
        assert c.penalty_s == expected_penalty
        assert math.isclose(c.total_time, raw + expected_penalty, abs_tol=1e-9)


@given(race_scenarios(end=False), st.data())
def test_add_then_remove_lap_is_a_round_trip(scenario, data):
    # TP-02
    engine = run(scenario)
    assume(not engine.is_over())
    state = engine.snapshot().rows
    candidates = [r.car_id for r in state if not r.finished and not r.dnf]
    assume(candidates)
    car_id = data.draw(st.sampled_from(candidates))
    t = engine.now + 1.0
    before = engine.snapshot(t)
    engine.add_lap(car_id, t)
    assume(not engine.is_over())
    engine.remove_last_lap(car_id)
    assert engine.snapshot(t) == before


@given(race_scenarios(end=True), st.lists(st.tuples(st.sampled_from(["cross", "add", "remove", "dnf", "end"]), st.integers(0, 3), st.floats(0, 500)), max_size=10))
def test_nothing_changes_after_finish(scenario, extra):
    # TP-11
    engine = run(scenario)
    engine.end_session(scenario.last_time + 100)
    assume(engine.is_finished())
    later = scenario.last_time + 1000
    before = (engine.snapshot(later), engine.classification())
    for kind, car_index, dt in extra:
        car_id = engine.cars[car_index % len(engine.cars)].id
        apply_action(engine, (kind, car_id, scenario.last_time + 100 + dt))
    assert (engine.snapshot(later), engine.classification()) == before


@given(race_scenarios(corrections=False, dnf=False, end=False, finish=False), st.randoms(use_true_random=False))
def test_arrival_order_does_not_matter(scenario, rnd):
    # TP-14 (advisory): same timed crossings, different arrival order, same standings.
    in_order = run(scenario)
    shuffled = build(scenario)
    structural = [a for a in scenario.sorted_actions() if a[0] in ("sequence", "lights_out")]
    crossings = [a for a in scenario.actions if a[0] == "cross"]
    rnd.shuffle(crossings)
    for action in structural + crossings:
        apply_action(shuffled, action)
    t = scenario.last_time + 1
    assert in_order.snapshot(t) == shuffled.snapshot(t)


def _qualifying_ranking_sorted(engine):
    _invariants(engine)
    rows = engine.snapshot().rows
    timed = [r for r in rows if r.best_lap is not None]
    untimed = [r for r in rows if r.best_lap is None]
    # TP-12: timed cars first, by best lap; untimed last in settings order.
    assert rows[: len(timed)] == tuple(timed)
    assert all(a.best_lap <= b.best_lap for a, b in zip(timed, timed[1:]))
    order = list(engine.settings.car_ids)
    assert [r.car_id for r in untimed] == sorted((r.car_id for r in untimed), key=order.index)


@given(qualifying_scenarios())
def test_qualifying_ranking_is_sorted_after_every_command(scenario):
    run(scenario, check=_qualifying_ranking_sorted)


@given(qualifying_scenarios(end=False))
def test_qualifying_ends_only_after_time_zero_or_end(scenario):
    engine = run(scenario)
    # BR-96: without End, qualifying finishes only when every car is done or retired.
    if engine.is_finished():
        assert all(r.finished or r.dnf for r in engine.snapshot().rows)
    if engine.status is Status.RUNNING:
        assert engine.snapshot().time_left > 0
