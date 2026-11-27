"""NFR-P1: snapshot of 4 cars and 100 laps in under 5 ms on average."""

import time

from engine_helpers import race

from race_engine import Origin


def test_snapshot_is_fast_enough():
    e = race(car_ids=("nor", "pia", "ver", "had"), laps=100, min_lap=5.0)
    e.start_sequence_began(0.0)
    e.lights_out(5.0)
    for i, car_id in enumerate(("nor", "pia", "ver", "had")):
        e.crossing(car_id, 5.3 + 0.1 * i)
        for k in range(1, 100):
            e.crossing(car_id, 5.0 + k * (12.0 + 0.1 * i), Origin.CAMERA)
    runs = 20
    start = time.perf_counter()
    for i in range(runs):
        e.tick(2000.0 + i)  # new time each run, so nothing is cached
        e.snapshot()
    average_ms = (time.perf_counter() - start) / runs * 1000
    assert average_ms < 5.0, f"snapshot took {average_ms:.2f} ms"
