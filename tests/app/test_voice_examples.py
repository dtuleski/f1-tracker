"""Example-based tests for the Mac voice (RC-16 to RC-21)."""

from app_helpers import make_service
from fastapi.testclient import TestClient

from app.commentary import CRITICAL, FILLER, NORMAL, Line
from app.server import create_app
from app.voice import MacVoice, VoiceSettings, best_pair, parse_voices

SAY_LIST = """Albert              en_US    # Hello! My name is Albert.
Bubbles             en_US    # Hello! My name is Bubbles.
Daniel (English (UK)) en_GB    # Hello! My name is Daniel.
Daniel (English (UK)) en_GB    # Hello! My name is Daniel.
Eddy (English (UK)) en_GB    # Hello! My name is Eddy.
Jamie (Premium)     en_GB    # Hello! My name is Jamie.
Karen               en_AU    # Hello! My name is Karen.
Matilda (Premium)   en_AU    # Hello! My name is Matilda.
Amélie              fr_CA    # Bonjour! Je m’appelle Amélie.
"""
BASIC = "\n".join(l for l in SAY_LIST.splitlines() if "Premium" not in l)


class FakeProcess:
    def __init__(self, cmd):
        self.cmd = cmd

    def wait(self, timeout=None):
        return 0

    def poll(self):
        return 0


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def voice(listing=SAY_LIST, settings=None):
    store = {"s": settings or VoiceSettings()}
    started = []
    clock = Clock()
    v = MacVoice(
        lambda: store["s"],
        lambda s: store.update(s=s),
        list_voices=lambda: listing,
        start_process=lambda cmd: started.append(cmd) or FakeProcess(cmd),
        now=clock,
    )
    return v, started, clock, store


def line(i, text, priority=NORMAL, speaker="lead"):
    return Line(i, speaker, text, priority, 0.0)


def test_parse_keeps_english_best_first_without_duplicates():
    names = [v.name for v in parse_voices(SAY_LIST)]
    assert names[:2] == ["Jamie (Premium)", "Matilda (Premium)"]
    assert names.count("Daniel (English (UK))") == 1 and "Amélie" not in names


def test_best_pair_prefers_premium_then_daniel_and_karen_never_joke_voices():
    assert best_pair(parse_voices(SAY_LIST)) == ("Jamie (Premium)", "Matilda (Premium)")
    assert best_pair(parse_voices(BASIC)) == ("Daniel (English (UK))", "Karen")


def test_lines_spoken_in_order_with_each_voice():
    v, started, clock, _ = voice()
    v.say([line(1, "Lights out!", CRITICAL), line(2, "Clean start.", NORMAL, "expert")])
    while (nxt := v.next_line()) is not None:
        v.speak(nxt)
    assert [c[-1] for c in started] == ["Lights out!", "Clean start."]
    assert "Jamie (Premium)" in started[0] and "Matilda (Premium)" in started[1]


def test_stale_lines_are_dropped_and_big_moments_jump_ahead():
    v, started, clock, _ = voice()
    v.say([line(1, "gap update", FILLER), line(2, "lap call", NORMAL)])
    clock.t += 4.0  # filler too old now, the lap call not yet
    v.say([line(3, "Takes the lead!", CRITICAL)])
    assert v.next_line().text == "Takes the lead!"
    assert v.next_line().text == "lap call"
    assert v.next_line() is None


def test_voice_off_says_nothing_and_settings_persist():
    v, started, clock, store = voice()
    v.configure(False, "Karen", None)
    v.say([line(1, "anything")])
    assert v.next_line() is None
    assert store["s"] == VoiceSettings(False, "Karen", None)
    assert v.status()["lead"] == "Karen" and v.status()["on"] is False


def test_api_lists_voices_and_saves_the_choice(tmp_path):
    service, clock, store, results, cars = make_service(tmp_path)
    v = MacVoice(store.get_voice_settings, store.save_voice_settings, list_voices=lambda: SAY_LIST,
                 start_process=lambda cmd: FakeProcess(cmd))
    service.voice = v
    with TestClient(create_app(service, store, results)) as client:
        d = client.get("/api/voice").json()
        assert d["engine"] == "mac" and d["lead"] == "Jamie (Premium)" and d["voices"][0]["quality"] == 2
        r = client.put("/api/voice", json={"on": True, "lead": "Karen", "expert": None})
        assert r.status_code == 200 and r.json()["lead"] == "Karen"
        assert store.get_voice_settings().lead == "Karen"
        r = client.put("/api/voice", json={"on": True, "lead": "Nobody", "expert": None})
        assert r.status_code == 400 and "not installed" in r.json()["error"]
        assert client.get("/api/state").json()["voice"]["engine"] == "mac"
        assert client.post("/api/voice/test").status_code == 200


def test_commentary_reaches_the_mac_voice(tmp_path):
    service, clock, store, results, (nor, pia) = make_service(tmp_path)
    v, started, _, _ = voice()
    service.voice = v
    service.create_race([nor.id, pia.id], [nor.id, pia.id], 3, 5.0, 1.0)
    texts = []
    while (nxt := v.next_line()) is not None:
        texts.append(nxt.text)
    assert texts and "Norris" in texts[0]


def test_without_a_mac_voice_the_browser_speaks(tmp_path):
    service, clock, store, results, cars = make_service(tmp_path)
    with TestClient(create_app(service, store, results)) as client:
        assert client.get("/api/voice").json()["engine"] == "browser"
        assert client.get("/api/state").json()["voice"] == {"engine": "browser"}
        assert client.put("/api/voice", json={"on": False}).status_code == 400
