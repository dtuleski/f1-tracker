"""Property-based round-trip tests for results files (TP-01)."""

import json
import tempfile
from pathlib import Path

from engine_strategies import qualifying_scenarios, race_scenarios, run
from hypothesis import assume, given
from hypothesis import strategies as st

from race_engine import ResultsStore
from race_engine.serialization import result_from_dict, result_to_dict


def _finished(scenario):
    engine = run(scenario)
    engine.end_session(scenario.last_time + 10)
    assume(engine.is_finished())
    return engine.to_result("2026-11-27T10:00:00+00:00")


@given(st.one_of(race_scenarios(), qualifying_scenarios()))
def test_result_dict_round_trip(scenario):
    result = _finished(scenario)
    assert result_from_dict(json.loads(json.dumps(result_to_dict(result)))) == result


@given(st.one_of(race_scenarios(), qualifying_scenarios()))
def test_results_file_round_trip(scenario):
    result = _finished(scenario)
    with tempfile.TemporaryDirectory() as d:
        store = ResultsStore(Path(d))
        assert store.load(store.save(result)) == result
