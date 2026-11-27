"""Example-based tests for results files and session logs (US-16, NFR-R1, NFR-R2)."""

import json

from engine_helpers import CARS, racing, started_race

from race_engine import ResultsStore, SessionType
from race_engine.session_log import SessionLog, find_unfinished, read_log, recover

STARTED = "2026-11-27T10:15:30+00:00"


def finished_race():
    e = racing(started_race(laps=1))
    e.crossing("nor", 12.0)
    e.crossing("pia", 12.5)
    assert e.is_finished()
    return e


def test_save_and_read_back(tmp_path):
    store = ResultsStore(tmp_path / "results")
    result = finished_race().to_result(STARTED)
    path = store.save(result)
    assert path.name == "2026-11-27_10-15-30_race.json"
    assert store.load(path) == result


def test_file_contains_everything(tmp_path):
    store = ResultsStore(tmp_path)
    path = store.save(finished_race().to_result(STARTED))
    data = json.loads(path.read_text())
    for key in ("started_at", "session_type", "settings", "cars", "events", "laps_per_car", "penalties", "dnfs", "classification"):
        assert key in data


def test_never_overwrites(tmp_path):
    store = ResultsStore(tmp_path)
    result = finished_race().to_result(STARTED)
    first = store.save(result)
    second = store.save(result)
    assert first != second and first.exists() and second.exists()
    assert store.list_results()[0].name >= store.list_results()[1].name


def _logged_race(directory):
    e = started_race(laps=1)
    log = SessionLog.create(directory, "s1", SessionType.RACE, e.settings, e.cars, STARTED)
    for ev in e.events:
        log.append(ev)
    e.add_listener(log.append)
    return e, log


def test_session_log_records_every_event(tmp_path):
    e, log = _logged_race(tmp_path)
    racing(e)
    e.crossing("nor", 12.0)
    logged = read_log(log.path)
    assert logged.events == e.events
    assert not logged.closed
    assert find_unfinished(tmp_path) == [log.path]


def test_recover_interrupted_race(tmp_path):
    e, log = _logged_race(tmp_path / "sessions")
    racing(e)
    e.crossing("nor", 12.0)
    # The app stops here without closing the log.
    store = ResultsStore(tmp_path / "results")
    saved = recover(log.path, store)
    assert saved is not None
    result = store.load(saved)
    assert result.classification.winner_car_id == "nor"
    assert find_unfinished(tmp_path / "sessions") == []


def test_half_written_last_line_is_skipped(tmp_path):
    e, log = _logged_race(tmp_path)
    racing(e)
    with log.path.open("a") as f:
        f.write('{"type": "event", "seq": 99, "ki')
    assert read_log(log.path).events == e.events


def test_recover_never_started_race_saves_nothing(tmp_path):
    from engine_helpers import race

    e = race()
    log = SessionLog.create(tmp_path, "s2", SessionType.RACE, e.settings, e.cars, STARTED)
    e.add_listener(log.append)
    e.start_sequence_began(0.0)
    assert recover(log.path, ResultsStore(tmp_path / "results")) is None
    assert read_log(log.path).closed
    assert len(CARS) == 4
