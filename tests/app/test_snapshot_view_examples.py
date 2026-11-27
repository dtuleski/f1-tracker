"""Example-based tests for the page view of snapshots."""

from engine_helpers import qualifying, race, racing, started_race

from app.snapshot_view import session_view


def test_race_rows_are_formatted_for_the_page():
    e = racing(started_race(laps=10))
    e.crossing("nor", 12.0)
    e.crossing("pia", 12.4)
    view = session_view(e, now=13.0, session_id="s1")
    assert view["lap_text"] == "LAP 2/10"
    assert view["clock"] == "0:13.000"
    first, second = view["rows"]
    assert (first["code"], first["gap"], first["last_lap"], first["last_lap_color"]) == ("NOR", "LEADER", "12.000", "purple")
    assert (second["code"], second["gap"], second["interval"]) == ("PIA", "+0.400", "+0.400")
    assert first["color"] == "#FF8000" and first["slot"] == 1
    assert view["classification"] is None and not view["over"]
    assert [c["code"] for c in view["controls"]] == ["NOR", "PIA"]


def test_penalty_and_results_view():
    e2 = race(laps=1, penalty=5.0)
    e2.start_sequence_began(0.0)
    e2.crossing("pia", 2.0)
    e2.lights_out(5.0)
    e2.crossing("nor", 5.3)
    e2.crossing("pia", 17.0)
    e2.crossing("nor", 18.0)
    view = session_view(e2, now=20.0, session_id="s2", result_file="x.json")
    assert view["over"]
    pia = next(r for r in view["rows"] if r["code"] == "PIA")
    assert pia["penalty"] == "+5s" and pia["jump_start"]
    c = view["classification"]
    assert c["winner"]["code"] == "NOR"
    assert c["rows"][1]["gap"] == "+4.000" and c["rows"][1]["penalty"] == "+5s"
    assert c["fastest_lap"]["code"] == "PIA"
    assert view["result_file"] == "x.json"


def test_qualifying_shows_countdown():
    q = qualifying(duration=180.0)
    assert session_view(q, now=0.0, session_id="q")["clock"] == "3:00"
    q.start_qualifying(0.0)
    view = session_view(q, now=61.0, session_id="q")
    assert view["clock"] == "1:59" and view["lap_text"] == ""


def test_lights_during_sequence():
    e = race()
    e.start_sequence_began(0.0)
    assert session_view(e, now=2.5, session_id="s")["lights_on"] == 3
