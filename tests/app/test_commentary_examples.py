"""Example-based tests for the race commentator (RC-01 to RC-14)."""

import asyncio
import random

from app_helpers import make_service, session

from app.commentary import CRITICAL, FILL_AFTER_S, TEMPLATES, Commentator, gap_text


def run(coro):
    return asyncio.run(coro)


def chatty(tmp_path):
    """The content tests listen at the chattiest level, so every line can be heard."""
    service, clock, store, *rest = make_service(tmp_path)
    store.save_commentary_level("chatty")
    return (service, clock, store, *rest)


def lines(service):
    return session(service)["commentary"]


def all_text(service):
    return " | ".join(f"{l['speaker']}: {l['text']}" for l in lines(service))


def said(service, *words):
    text = all_text(service).lower()
    return all(w.lower() in text for w in words)


async def race(service, clock, laps=3):
    ids = [c.id for c in service.store.list_cars()]
    service.create_race(ids, ids, laps, 5.0, 1.0, track_length_m=10.0)
    await service.start()
    await service.sequence_task
    return ids


def test_spoken_gaps():
    assert gap_text(0.02) == "less than a tenth"
    assert gap_text(0.31) == "three tenths"
    assert gap_text(0.1) == "one tenth"
    assert gap_text(1.24) == "1.2 seconds"


def test_intro_and_lights_out(tmp_path):
    service, clock, *_ = chatty(tmp_path)

    async def scenario():
        ids = [c.id for c in service.store.list_cars()]
        service.create_race(ids, ids, 5, 5.0, 1.0)
        assert said(service, "Norris", "5") and lines(service)[0]["speaker"] == "lead"
        await service.start()
        await service.sequence_task

    run(scenario())
    texts = [l["text"].lower() for l in lines(service)]
    assert any("light" in t or "start sequence" in t for t in texts)
    assert any(("lights out" in t) or ("away" in t and "go" in t) for t in texts)


def test_overtake_and_lead_change_are_called(tmp_path):
    service, clock, *_ = chatty(tmp_path)

    async def scenario():
        await race(service, clock, laps=5)
        clock.advance(0.2); service.sim_key(1)
        clock.advance(0.1); service.sim_key(2)  # start crossings, NOR ahead
        clock.advance(5.0); service.sim_key(1)  # NOR lap 1
        clock.advance(0.5); service.sim_key(2)  # PIA lap 1
        clock.advance(4.0); service.sim_key(2)  # PIA lap 2 first: takes the lead
        clock.advance(0.4); service.sim_key(1)

    run(scenario())
    lead_lines = [l for l in lines(service) if l["priority"] == CRITICAL]
    assert any("Piastri" in l["text"] and ("lead" in l["text"].lower() or "P1" in l["text"] or "ahead" in l["text"]) for l in lead_lines), all_text(service)


def test_fastest_lap_with_speed_and_final_lap_and_winner(tmp_path):
    service, clock, *_ = chatty(tmp_path)

    async def scenario():
        await race(service, clock, laps=2)
        clock.advance(0.2); service.sim_key(1)
        clock.advance(0.1); service.sim_key(2)
        clock.advance(5.0); service.sim_key(1)  # NOR lap 1, 5.3 s from lights out -> final lap
        assert said(service, "Norris", "kilometres an hour")
        assert any("last lap" in l["text"].lower() or "final lap" in l["text"].lower() for l in lines(service))
        clock.advance(0.6); service.sim_key(2)
        clock.advance(4.0); service.sim_key(1)  # NOR wins
        assert any("wins" in l["text"].lower() or "victory" in l["text"].lower() or "to win" in l["text"].lower()
                   for l in lines(service))
        clock.advance(0.7); service.sim_key(2)

    run(scenario())
    assert session(service)["status"] == "finished"
    assert said(service, "Piastri")  # second place mentioned at the end


def test_jump_start_is_called(tmp_path):
    service, clock, *_ = chatty(tmp_path)

    async def scenario():
        ids = [c.id for c in service.store.list_cars()]
        service.create_race(ids, ids, 3, 5.0, 1.0)
        await service.start()
        service.sim_key(2)  # PIA moves during the lights
        await service.sequence_task

    run(scenario())
    assert said(service, "Piastri", "5")
    assert any("jump" in l["text"].lower() or "moved before" in l["text"].lower() for l in lines(service))


def test_hand_correction_is_not_an_overtake(tmp_path):
    service, clock, *_ = chatty(tmp_path)

    async def scenario():
        await race(service, clock, laps=5)
        clock.advance(0.2); service.sim_key(1)
        clock.advance(0.1); service.sim_key(2)
        clock.advance(5.0); service.sim_key(1)
        clock.advance(0.5); service.sim_key(2)
        nor, pia = (c.id for c in service.store.list_cars())
        clock.advance(1.0); service.correct(pia, 1)  # hand-added lap moves PIA ahead

    run(scenario())
    last = lines(service)[-1]["text"].lower()
    assert "race control" in last or "lap count" in last, all_text(service)
    assert not any("goes past" in l["text"] or "takes the lead" in l["text"] for l in lines(service))


def test_qualifying_pole_changes_and_clock(tmp_path):
    service, clock, *_ = chatty(tmp_path)

    async def scenario():
        nor, pia = (c.id for c in service.store.list_cars())
        service.create_qualifying([nor, pia], minutes=1, min_lap_time_s=1)
        assert said(service, "qualifying", "1 minute")
        await service.start()
        clock.advance(1.0); service.sim_key(1)
        clock.advance(1.0); service.sim_key(2)
        clock.advance(5.0); service.sim_key(1)  # NOR lap 6.00 (from 1.0 to 7.0): benchmark
        assert said(service, "Norris", "6.00"), all_text(service)
        clock.advance(2.0); service.sim_key(2)  # PIA lap 7.00: P2
        assert said(service, "Piastri", "P2"), all_text(service)
        clock.advance(4.0); service.sim_key(2)  # PIA lap 4.00: new pole
        assert any(l["priority"] == CRITICAL and "Piastri" in l["text"] for l in lines(service))
        clock.advance(40.0); service.notify()  # the clock passes the 30 s mark
        assert said(service, "thirty seconds") or said(service, "half a minute"), all_text(service)
        service.end()

    run(scenario())
    assert any("pole" in l["text"].lower() and "Piastri" in l["text"] for l in lines(service))


def test_lines_rotate_and_never_repeat_twice_running():
    from race_engine import Car, SessionType

    c = Commentator([Car("a", 1, "Max Verstappen", "VER", "Red Bull", "#000000", 1)], SessionType.RACE, rng=random.Random(1))
    picks = [c._pick("lights_out") for _ in range(9)]
    assert all(x != y for x, y in zip(picks, picks[1:]))
    assert set(picks) == set(TEMPLATES["lights_out"])


def test_every_template_formats():
    values = dict(a="A", b="B", c="C", laps=10, lap=3, total=10, pos=2, gap="three tenths", time="4.50", speed="9.0",
                  pen="5", loss="a second", mins="3 minutes", n=2, left="2 minutes", spread="one tenth")
    for key, options in TEMPLATES.items():
        for option in options:
            assert option.format(**values), key


def test_expert_fills_quiet_moments(tmp_path):
    service, clock, *_ = chatty(tmp_path)

    async def scenario():
        await race(service, clock, laps=10)
        clock.advance(0.2); service.sim_key(1)
        clock.advance(0.1); service.sim_key(2)
        clock.advance(5.0); service.sim_key(1)
        clock.advance(0.5); service.sim_key(2)
        before = len(lines(service))
        clock.advance(FILL_AFTER_S + 0.5); service.notify()  # nothing happened for a while
        new = lines(service)[-1]
        assert len(lines(service)) > before and new["priority"] == 0

    run(scenario())


def test_qualifying_laps_added_by_hand_are_explained(tmp_path):
    # Seen live: the +1 buttons were used instead of the simulator, and the expert kept saying "no times".
    service, clock, *_ = chatty(tmp_path)

    async def scenario():
        nor, pia = (c.id for c in service.store.list_cars())
        service.create_qualifying([nor, pia], minutes=3, min_lap_time_s=1)
        await service.start()
        for _ in range(3):
            clock.advance(4.0); service.correct(nor, 1)
        clock.advance(FILL_AFTER_S + 1); service.notify()

    run(scenario())
    texts = [l["text"] for l in lines(service)]
    assert sum("added by hand" in t for t in texts) == 1  # once, not on every press
    assert "hand" in texts[-1].lower() and "no times" not in texts[-1].lower()



def test_normal_level_is_calmer_than_chatty(tmp_path):
    counts = {}
    for level in ("quiet", "normal", "chatty"):
        service, clock, store, *_ = make_service(tmp_path / level)
        store.save_commentary_level(level)

        async def scenario():
            await race(service, clock, laps=12)
            clock.advance(0.2); service.sim_key(1)
            clock.advance(0.1); service.sim_key(2)
            for _ in range(9):  # steady laps, nothing special happening
                clock.advance(5.0); service.sim_key(1)
                clock.advance(0.6); service.sim_key(2)
                for _ in range(4):
                    clock.advance(1.0); service.notify()

        run(scenario())
        counts[level] = service._session.commentator._next_id - 1
    assert counts["quiet"] < counts["normal"] < counts["chatty"], counts
    assert counts["normal"] <= counts["chatty"] / 2, counts


def test_big_moments_are_called_even_when_quiet(tmp_path):
    service, clock, store, *_ = make_service(tmp_path)
    store.save_commentary_level("quiet")

    async def scenario():
        await race(service, clock, laps=5)
        clock.advance(0.2); service.sim_key(1)
        clock.advance(0.1); service.sim_key(2)
        clock.advance(5.0); service.sim_key(1)
        clock.advance(0.5); service.sim_key(2)
        clock.advance(4.0); service.sim_key(2)  # PIA takes the lead

    run(scenario())
    assert any(l["priority"] == CRITICAL and "Piastri" in l["text"] for l in lines(service)), all_text(service)
