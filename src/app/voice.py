"""Mac voice (RC-16 to RC-21): the commentary spoken by macOS itself, with its best installed voices.

Browsers only offer some of the Mac's voices, and the downloadable Premium and
Enhanced voices (much less robotic) are often missing there. So the server
speaks each line with the ``say`` command, one at a time, from a background
thread. A line that has waited too long is dropped; a big moment jumps ahead.
The browser's own speech stays as the fallback when ``say`` is not available.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Optional, Sequence

from .commentary import CRITICAL, EXPERT, LEAD, Line

MAX_WAIT_S = {3: 12.0, 2: 7.0, 1: 4.5, 0: 3.0}  # same as the browser queue (RC-11)
RATE = {"lead": 205, "expert": 190}  # words per minute
LINE_RE = re.compile(r"^(?P<name>.+?)\s+(?P<locale>[a-z]{2,3}_[A-Z]{2,3})\s+#")
# Joke and character voices that come with macOS; never picked on their own.
NOVELTY = re.compile(
    r"^(Albert|Bad News|Bahh|Bells|Boing|Bubbles|Cellos|Deranged|Fred|Good News|Hysterical|Jester|Junior|Kathy|Organ|"
    r"Pipe Organ|Princess|Ralph|Superstar|Trinoids|Whisper|Wobble|Zarvox|Eddy|Flo|Grandma|Grandpa|Reed|Rocko|Sandy|Shelley)\b"
)
# Voices macOS only offers as Enhanced or Premium downloads (their names may not say so).
DOWNLOAD_ONLY = {"Jamie", "Serena", "Kate", "Oliver", "Stephanie", "Matilda", "Lee", "Zoe", "Ava", "Evan", "Nathan",
                 "Joelle", "Noelle", "Tom", "Allison", "Susan", "Isha", "Sangeeta", "Fiona", "Catherine", "Gordon"}
LEAD_FALLBACK = ("Daniel", "Arthur", "Oliver", "Jamie", "Serena", "Kate")
EXPERT_FALLBACK = ("Karen", "Moira", "Matilda", "Lee", "Samantha", "Tessa", "Rishi")
TEST_LINES = {
    LEAD: "Lights out and away we go! Norris leads into the first corner.",
    EXPERT: "That was a superb start. Verstappen will be looking for a way past.",
}


@dataclass(frozen=True)
class Voice:
    name: str
    locale: str

    @property
    def quality(self) -> int:
        """2 Premium, 1 Enhanced (or a voice that only exists as a download), 0 standard."""
        if "Premium" in self.name:
            return 2
        if "Enhanced" in self.name or self.name.split(" (")[0] in DOWNLOAD_ONLY:
            return 1
        return 0

    @property
    def label(self) -> str:
        return self.name if "(" in self.name else f"{self.name} ({self.locale.replace('_', '-')})"

    def to_dict(self) -> dict:
        return {"name": self.name, "locale": self.locale, "quality": self.quality, "label": self.label}


def parse_voices(text: str) -> list[Voice]:
    """English voices from ``say -v '?'``, best quality first, without duplicates."""
    seen: set[str] = set()
    out = []
    for raw in text.splitlines():
        m = LINE_RE.match(raw.strip())
        if not m or not m.group("locale").startswith("en_"):
            continue
        name = m.group("name").strip()
        if name in seen:
            continue
        seen.add(name)
        out.append(Voice(name, m.group("locale")))
    return sorted(out, key=lambda v: (-v.quality, NOVELTY.match(v.name) is not None, v.name))


def best_pair(voices: Sequence[Voice]) -> tuple[Optional[str], Optional[str]]:
    """RC-17: a British voice for the lead and another English voice for the expert, best quality first."""
    usable = [v for v in voices if not NOVELTY.match(v.name)]

    def first(names: Sequence[str], exclude: Optional[str] = None) -> Optional[str]:
        for n in names:
            for v in usable:
                if v.name != exclude and (v.name == n or v.name.startswith(n + " ")):
                    return v.name
        return None

    good = [v for v in usable if v.quality > 0]
    lead = next((v.name for v in good if v.locale == "en_GB"), None) or first(LEAD_FALLBACK)
    lead = lead or next((v.name for v in usable if v.locale == "en_GB"), None) or (usable[0].name if usable else None)
    expert = next((v.name for v in good if v.name != lead and v.locale != "en_GB"), None)
    expert = expert or next((v.name for v in good if v.name != lead), None) or first(EXPERT_FALLBACK, lead)
    expert = expert or next((v.name for v in usable if v.name != lead), None) or lead
    return lead, expert


@dataclass
class VoiceSettings:
    on: bool = True
    lead: Optional[str] = None  # None: pick the best installed voice
    expert: Optional[str] = None

    def to_dict(self) -> dict:
        return {"on": self.on, "lead": self.lead, "expert": self.expert}

    @staticmethod
    def from_dict(d: Optional[dict]) -> "VoiceSettings":
        d = d or {}
        return VoiceSettings(bool(d.get("on", True)), d.get("lead") or None, d.get("expert") or None)


def _list_voices() -> str:
    return subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=10).stdout


@dataclass
class _Queued:
    line: Line
    at: float


class MacVoice:
    engine = "mac"

    def __init__(
        self,
        settings: Callable[[], VoiceSettings],
        save_settings: Callable[[VoiceSettings], None],
        list_voices: Callable[[], str] = _list_voices,
        start_process: Callable[[list[str]], "subprocess.Popen"] = lambda cmd: subprocess.Popen(cmd),
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self._settings = settings
        self._save = save_settings
        self._list = list_voices
        self._start = start_process
        self._now = now
        self._voices: Optional[list[Voice]] = None
        self._queue: list[_Queued] = []
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._process: Optional[subprocess.Popen] = None
        self._thread: Optional[threading.Thread] = None
        self.spoken: list[tuple[str, str]] = []  # (voice, text), for tests and the log

    @staticmethod
    def available() -> bool:
        return shutil.which("say") is not None

    # ----- voices and settings ---------------------------------------------

    def voices(self, refresh: bool = False) -> list[Voice]:
        if self._voices is None or refresh:
            try:
                self._voices = parse_voices(self._list())
            except (OSError, subprocess.SubprocessError):
                self._voices = []
        return self._voices

    def chosen(self) -> tuple[Optional[str], Optional[str]]:
        s = self._settings()
        names = {v.name for v in self.voices()}
        auto_lead, auto_expert = best_pair(self.voices())
        lead = s.lead if s.lead in names else auto_lead
        expert = s.expert if s.expert in names else auto_expert
        return lead, expert

    def status(self) -> dict:
        lead, expert = self.chosen()
        return {"engine": self.engine, "on": self._settings().on, "lead": lead, "expert": expert}

    def configure(self, on: bool, lead: Optional[str], expert: Optional[str]) -> dict:
        self._save(VoiceSettings(on, lead or None, expert or None))
        if not on:
            self.silence()
        return self.status()

    # ----- speaking ----------------------------------------------------------

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="voice", daemon=True)
            self._thread.start()

    def close(self) -> None:
        self._stop.set()
        self._wake.set()
        self.silence()

    def say(self, lines: Sequence[Line]) -> None:
        if not lines or not self._settings().on:
            return
        with self._lock:
            now = self._now()
            self._queue.extend(_Queued(line, now) for line in lines)
        self._wake.set()

    def test(self) -> None:
        """RC-20: one line from each commentator."""
        now = self._now()
        self.say([Line(-1, LEAD, TEST_LINES[LEAD], CRITICAL, now), Line(-2, EXPERT, TEST_LINES[EXPERT], CRITICAL, now)])

    def silence(self) -> None:
        with self._lock:
            self._queue = []
            process = self._process
        if process is not None and process.poll() is None:
            process.terminate()

    def next_line(self) -> Optional[Line]:
        """RC-11: drop lines that waited too long; critical lines first."""
        with self._lock:
            now = self._now()
            self._queue = [q for q in self._queue if now - q.at <= MAX_WAIT_S.get(q.line.priority, 4.0)]
            if not self._queue:
                return None
            big = next((i for i, q in enumerate(self._queue) if q.line.priority >= CRITICAL), 0)
            return self._queue.pop(big).line

    def speak(self, line: Line) -> None:
        lead, expert = self.chosen()
        voice = lead if line.speaker == LEAD else expert
        cmd = ["say", "-r", str(RATE.get(line.speaker, 195))]
        if voice:
            cmd += ["-v", voice]
        cmd.append(line.text)
        self.spoken.append((voice or "", line.text))
        process = self._start(cmd)
        with self._lock:
            self._process = process
        try:
            process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            process.kill()
        finally:
            with self._lock:
                self._process = None

    def _run(self) -> None:
        while not self._stop.is_set():
            line = self.next_line()
            if line is None:
                self._wake.wait(0.5)
                self._wake.clear()
                continue
            if not self._settings().on:
                continue
            try:
                self.speak(line)
            except (OSError, subprocess.SubprocessError):
                time.sleep(0.5)  # speech must never stop the app
