"""Property-based round-trip tests for the garage and defaults files (PBT-02)."""

import tempfile
from dataclasses import replace
from pathlib import Path

from engine_strategies import car_lists
from hypothesis import given
from hypothesis import strategies as st

from app.setup_store import Defaults, SetupStore


@given(car_lists(max_tag=34))
def test_saved_cars_read_back_exactly(cars):
    with tempfile.TemporaryDirectory() as d:
        store = SetupStore(Path(d))
        saved = [store.save_car(replace(c, id="")) for c in cars]
        assert store.list_cars() == saved
        assert SetupStore(Path(d)).list_cars() == saved


@given(
    st.builds(
        Defaults,
        laps=st.integers(1, 100),
        qualifying_minutes=st.floats(1, 30, allow_nan=False),
        jump_start_penalty_s=st.floats(0, 60, allow_nan=False),
        min_lap_time_s=st.floats(0.5, 60, allow_nan=False),
    )
)
def test_defaults_read_back_exactly(defaults):
    with tempfile.TemporaryDirectory() as d:
        store = SetupStore(Path(d))
        store.save_defaults(defaults)
        assert SetupStore(Path(d)).get_defaults() == defaults
