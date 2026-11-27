"""Example-based tests for the Session Service (US-5 to US-9, US-13 to US-16, NFR-R1, NFR-R2)."""

import asyncio

import pytest
from app_helpers import make_service, row, session

from race_engine import CrossingEvent, Origin
from race_engine.session_log import read_log

from app.session_service import SessionError, SessionService


def run(coro):
    return asyncio.run(coro)


async def start_race(service, clock, laps=2, penalty=5.0):
    ids = [c.id for c in service.store.list_cars()]
    service.create_race(ids, ids, laps, penalty, 5.0)
    await service.start()
    return ids


def test_full_race_in_simulation(tmp_path):
    service, clock, store, results, cars = make_service(tmp_path)
    lights = []
    service.subscribe(lambda s: s["session"] and lights.append((s["session"]["status"], s["session"]["lights_on"])))

    async def scenario():
        await start_race(service, clock, laps=2)
        await service.sequence_task
        assert session(service)["status"] == "running"
        clock.advance(0.3); service.sim_key(1)  # start crossings
        clock.advance(0.1); service.sim_key(2)
        clock.advance(12.0); service.sim_key(1)  # NOR lap 1
        clock.advance(0.5); service.sim_key(2)  # PIA lap 1
        assert session(service)["final_lap"]
        assert row(service, "PIA")["gap"] == "+0.500"
        clock.advance(12.0); service.sim_key(1)  # NOR wins
        assert session(service)["chequered"]
        clock.advance(0.7); service.sim_key(2)

    run(scenario())
    s = session(service)
    assert s["status"] == "finished" and s["over"]
    assert s["classification"]["winner"]["code"] == "NOR"
    assert s["result_file"] and (results.directory / s["result_file"]).exists()
    # Lights went on one by one, then out.
    on = [n for status, n in lights if status == "sequence"]
    assert on[:5] == [1, 2, 3, 4, 5]
    assert ("running", 0) in lights


def test_jump_start_during_lights(tmp_path):
    service, clock, *_ = make_service(tmp_path)

    async def scenario():
        await start_race(service, clock)
        service.sim_key(2)  # PIA crosses before lights out
        await service.sequence_task

    run(scenario())
    r = row(service, "PIA")
    assert r["jump_start"] and r["penalty"] == "+5s"


def test_abort_then_restart(tmp_path):
    service, clock, *_ = make_service(tmp_path)

    async def scenario():
        await start_race(service, clock)
        service.abort()
        assert session(service)["status"] == "ready"
        await service.start()
        await service.sequence_task

    run(scenario())
    assert session(service)["status"] == "running"


def test_end_before_lights_out_cancels_and_saves_nothing(tmp_path):
    service, clock, store, results, _ = make_service(tmp_path)

    async def scenario():
        await start_race(service, clock)
        service.end()

    run(scenario())
    assert session(service)["status"] == "cancelled"
    assert results.list_results() == []
    service.close()
    assert service.state()["session"] is None


def test_qualifying_sets_default_grid(tmp_path):
    service, clock, store, results, (nor, pia) = make_service(tmp_path)

    async def scenario():
        service.create_qualifying([nor.id, pia.id], 1.0, 5.0)
        await service.start()
        clock.advance(2.0); service.sim_key(2)  # PIA out lap
        clock.advance(0.5); service.sim_key(1)  # NOR out lap
        clock.advance(11.0); service.sim_key(2)  # PIA 11.0
        clock.advance(1.5); service.sim_key(1)  # NOR 12.5
        service.end()

    run(scenario())
    assert session(service)["classification"]["winner"]["code"] == "PIA"
    assert store.get_last_qualifying_order() == [pia.id, nor.id]
    assert service.default_grid([nor.id, pia.id]) == [pia.id, nor.id]


def test_corrections_and_dnf(tmp_path):
    service, clock, *_ = make_service(tmp_path)

    async def scenario():
        ids = await start_race(service, clock, laps=5)
        await service.sequence_task
        clock.advance(0.3); service.sim_key(1)
        clock.advance(12.0)
        service.correct(ids[0], 1)
        assert row(service, "NOR")["laps"] == 1 and row(service, "NOR")["last_lap_manual"]
        service.correct(ids[0], -1)
        assert row(service, "NOR")["laps"] == 0
        with pytest.raises(SessionError):
            service.correct(ids[0], 2)
        service.dnf(ids[1])
        assert row(service, "PIA")["dnf"]

    run(scenario())


def test_invalid_setup_gives_readable_messages(tmp_path):
    service, clock, store, results, (nor, pia) = make_service(tmp_path)
    with pytest.raises(SessionError, match="Laps must be between"):
        service.create_race([nor.id], [nor.id], 0, 5.0, 5.0)
    with pytest.raises(SessionError, match="no longer in the garage"):
        service.create_race(["ghost"], ["ghost"], 5, 5.0, 5.0)
    service.create_race([nor.id], [nor.id], 5, 5.0, 5.0)
    with pytest.raises(SessionError, match="still running"):
        service.create_qualifying([nor.id], 3.0, 5.0)


def test_actions_without_session_are_refused(tmp_path):
    service, *_ = make_service(tmp_path)
    with pytest.raises(SessionError, match="no session"):
        service.end()


def test_unknown_tag_is_reported_not_counted(tmp_path):
    service, clock, *_ = make_service(tmp_path)

    async def scenario():
        await start_race(service, clock)
        await service.sequence_task
        service.on_crossing(CrossingEvent(tag_id=999, time=clock.now(), origin=Origin.CAMERA))

    run(scenario())
    assert service.state()["unknown_tags"] == [999]
    assert all(r["laps"] == 0 for r in session(service)["rows"])


def test_every_event_is_logged_before_the_update(tmp_path):
    service, clock, *_ = make_service(tmp_path)
    logged_counts = []

    def check(state):
        if service.engine is not None:
            on_disk = read_log(next((tmp_path / "data" / "sessions").glob("*.jsonl"))).events
            logged_counts.append(len(on_disk) == len(service.engine.events))

    service.subscribe(check)

    async def scenario():
        await start_race(service, clock)
        await service.sequence_task
        clock.advance(0.3); service.sim_key(1)

    run(scenario())
    assert logged_counts and all(logged_counts)


def test_interrupted_session_can_be_recovered(tmp_path):
    service, clock, store, results, _ = make_service(tmp_path)

    async def scenario():
        await start_race(service, clock, laps=5)
        await service.sequence_task
        clock.advance(0.3); service.sim_key(1)
        clock.advance(12.0); service.sim_key(1)

    run(scenario())
    # The app stops here. A new app finds the open log.
    fresh = SessionService(store, results, tmp_path / "data" / "sessions", clock, service.source, tick_interval=None)
    names = fresh.state()["recovery"]
    assert len(names) == 1
    out = fresh.recover(names[0])
    assert out["result_file"]
    assert fresh.state()["recovery"] == []
    assert results.load(results.directory / out["result_file"]).classification.winner_car_id == store.list_cars()[0].id
