"""Race commentator (RC-01 to RC-14): two voices commenting on what happens, like an F1 broadcast.

The commentator watches the engine's snapshots (never the camera) and compares
each one with the one before: lights, overtakes, fastest laps, gaps, the final
lap, the flag, jump starts, DNFs, and in qualifying pole changes and the clock.
Each situation has several hand-written lines, picked in turn so they don't
repeat. The lead commentator calls what happens; the expert adds context and
fills quiet moments. Nothing here can invent an event: every line comes from
the engine's own numbers.

Lines carry a priority; the browser speaks them in order and drops lines that
have waited too long (an old gap update is worse than silence).
"""

from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass
from typing import Callable, Mapping, Optional, Sequence

from race_engine import Car, Classification, GapKind, Lap, LapColor, SessionSnapshot, SessionType, StandingRow, Status

CRITICAL, HIGH, NORMAL, FILLER = 3, 2, 1, 0
LEAD, EXPERT = "lead", "expert"
FILL_AFTER_S = 7.0  # RC-09: in Chatty, the expert speaks up after this long without a line
KEEP_LINES = 40
EXPERT_FOLLOW_UP = 0.5  # chance the expert adds to a big moment
SLOW_LAP = 1.25  # a lap this much slower than the car's best is worth a word
GAP_TREND_S = 0.3  # a gap change this big over a lap is "closing" or "pulling away"
TIME_MARKS = (60, 30, 10)
NUMBERS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]

TEMPLATES: dict[str, list[str]] = {
    # ----- race --------------------------------------------------------------
    "race_intro": [
        "Welcome to the race! {laps} laps today, and {a} starts from pole.",
        "Hello and welcome. {laps} laps ahead of us, {a} lines up on pole position.",
        "It's race day! {a} on pole for this {laps}-lap race.",
    ],
    "race_intro_grid": [
        "{b} is alongside on the front row. This could be close.",
        "{b} starts second and will be looking at the inside into the first corner.",
        "Watch {b} from second on the grid, the start is everything here.",
    ],
    "lights": [
        "The lights are coming on.",
        "Here we go, the red lights are coming on.",
        "Engines up, the start sequence is under way.",
    ],
    "aborted": [
        "The start has been aborted! We'll go again.",
        "Hold on, the start is aborted.",
    ],
    "lights_out": [
        "Lights out and away we go!",
        "It's lights out, and we are racing!",
        "Away they go! The race is on!",
    ],
    "start_expert": [
        "Clean getaway, nobody got bogged down there.",
        "That's the hardest part done. Now it's about rhythm.",
        "Good launch. Let's see who settles in first.",
    ],
    "jump_start": [
        "Jump start for {a}! That's a {pen}-second penalty.",
        "{a} moved before the lights went out! {pen} seconds will be added.",
        "Oh no, {a} jumped the start. A {pen}-second penalty.",
    ],
    "jump_start_expert": [
        "Too eager. {a} will have to build a gap to cover that.",
        "That penalty could decide the race.",
    ],
    "overtake": [
        "{a} goes past {b}! Up to P{pos}.",
        "And {a} is through on {b}! P{pos} now.",
        "Overtake! {a} gets the better of {b}.",
        "{a} makes it stick, {b} drops behind.",
    ],
    "takes_lead": [
        "{a} takes the lead! {b} has lost P1!",
        "New leader! {a} is ahead of {b}!",
        "{a} is through into the lead!",
    ],
    "overtake_expert_pace": [
        "That was coming, {a} was {gap} quicker on that lap.",
        "{a} had {gap} in hand on that lap, and made it count.",
    ],
    "overtake_expert": [
        "{b} will want that place back.",
        "Great move. {b} left the door open.",
        "That's racing! {b} has to respond now.",
    ],
    "first_fastest": [
        "{a} sets the first benchmark, {time}.",
        "First timed lap of the race goes to {a}, {time}.",
    ],
    "fastest_lap": [
        "Fastest lap of the race for {a}, {time}!",
        "Purple lap! {a} goes quickest with {time}.",
        "{a} lights up the timing screen, {time}, the fastest lap so far.",
    ],
    "lap_speed": [
        "That lap was {speed} kilometres an hour.",
        "An average of {speed} kilometres an hour on that lap.",
    ],
    "fastest_expert": [
        "That is a very tidy lap.",
        "Everything came together on that one.",
    ],
    "personal_best": [
        "Personal best for {a}, {time}.",
        "{a} goes green, a personal best, {time}.",
        "Improvement from {a}, {time}.",
    ],
    "slow_lap": [
        "A scruffy lap for {a}, {loss} down on the best.",
        "{a} lost {loss} on that lap. Something went wrong there.",
        "That was costly for {a}, {loss} slower than the best lap.",
    ],
    "lapped": [
        "{a} laps {b}!",
        "{b} has been lapped by {a}.",
        "{a} comes round to put a lap on {b}.",
    ],
    "dnf": [
        "{a} is out of the race!",
        "Disaster for {a}, that's a retirement.",
        "{a} will not finish this one.",
    ],
    "race_control": [
        "Race control has corrected the lap count.",
        "The lap count has been adjusted by race control.",
    ],
    "lap_call": [
        "Lap {lap} of {total}. {a} leads {b} by {gap}.",
        "{a} still in front on lap {lap}, {gap} ahead of {b}.",
        "Into lap {lap}, {a} from {b}, the gap {gap}.",
    ],
    "lap_call_alone": [
        "Lap {lap} of {total} for {a}. Last lap {time}.",
        "{a} on lap {lap} of {total}.",
    ],
    "closing": [
        "{b} is closing in! The gap down to {gap}.",
        "{b} has taken time out of {a}, just {gap} now.",
        "Here comes {b}! Only {gap} behind {a}.",
    ],
    "pulling_away": [
        "{a} is pulling away, {gap} to {b} now.",
        "{a} stretches the lead to {gap}.",
        "{b} can't hold on, {a} is {gap} up the road.",
    ],
    "two_to_go": [
        "Two laps to go! {a} leads by {gap}.",
        "Just two laps left, {a} in front by {gap}.",
    ],
    "two_to_go_alone": ["Two laps to go for {a}."],
    "final_lap": [
        "Final lap! {a} leads {b} by {gap}!",
        "It's the last lap! {a} from {b}, {gap} between them!",
        "Final lap, {a} has {gap} in hand over {b}.",
    ],
    "final_lap_alone": ["Final lap for {a}!", "Here's the last lap!"],
    "chequered": [
        "Chequered flag! {a} wins the race!",
        "And {a} takes the chequered flag! Victory!",
        "{a} crosses the line to win it!",
    ],
    "chequered_expert": [
        "A brilliant drive from {a}.",
        "{a} was in control of that one.",
        "What a race. {a} deserved that.",
    ],
    "penalty_winner": [
        "After the penalty, it's {a} who wins the race!",
        "The penalty changes everything, {a} is the winner!",
    ],
    "podium": [
        "{b} finishes second.",
        "{b} takes second place.",
    ],
    "podium_three": [
        "{b} finishes second, {c} completes the podium.",
        "{b} second, and {c} third.",
    ],
    "cancelled": ["The race has been cancelled."],
    # ----- qualifying ----------------------------------------------------------
    "quali_intro": [
        "Welcome to qualifying! {mins} on the clock, {n} cars chasing pole.",
        "It's qualifying time. {mins} to set the fastest lap.",
    ],
    "quali_start": [
        "The clock is running, qualifying is under way.",
        "Green light, the session has begun.",
        "And we're off, the qualifying clock is ticking.",
    ],
    "quali_benchmark": [
        "{a} sets the first time, {time}.",
        "First lap on the board for {a}, {time}.",
        "{a} goes top with {time}.",
    ],
    "quali_new_pole": [
        "{a} takes provisional pole! {time}, {gap} quicker than {b}!",
        "New fastest time! {a} goes P1 with {time}!",
        "{a} knocks {b} off the top with a {time}!",
    ],
    "quali_improve_pole": [
        "{a} improves at the top, {time}.",
        "{a} goes even quicker, {time}, and extends the margin to {gap}.",
        "{a} finds more time, {time}.",
    ],
    "quali_off_pole": [
        "{a} improves to {time}, P{pos}, {gap} off pole.",
        "{time} for {a}, that's P{pos}, {gap} short of pole.",
        "{a} goes P{pos} with {time}. Still {gap} to find.",
    ],
    "quali_time_60": ["One minute left in qualifying.", "Sixty seconds to go!"],
    "quali_time_30": ["Thirty seconds remaining.", "Half a minute left on the clock."],
    "quali_time_10": ["Ten seconds! Last chance to start a lap!", "Ten seconds to go!"],
    "quali_flag": [
        "The chequered flag is out! Any lap already started still counts.",
        "Time is up! Final laps to come.",
    ],
    "quali_pole": [
        "Pole position for {a}, with {time}!",
        "{a} is on pole! {time} was the lap.",
        "{a} takes pole position, {time}.",
    ],
    "quali_pole_expert": [
        "{b} will start alongside, {gap} back.",
        "{b} second, {gap} off. The race should be close.",
    ],
    # ----- the expert filling quiet moments (RC-09) ----------------------------
    "filler_close": [
        "{b} is right on the gearbox of {a}, just {gap}.",
        "Only {gap} between {a} and {b}. Can {b} find a way past?",
        "{a} can't make a mistake here, {b} is {gap} behind.",
    ],
    "filler_gap": [
        "{a} has {gap} over {b}. Comfortable, for now.",
        "The gap from {a} to {b} is {gap}.",
        "{b} needs to find something, {gap} back from {a}.",
    ],
    "filler_consistent": [
        "Lovely rhythm from {a}, the last three laps within {spread}.",
        "{a} is metronomic, three laps all within {spread}.",
    ],
    "filler_speed": [
        "{a}'s last lap was {speed} kilometres an hour.",
        "{a} is averaging {speed} kilometres an hour on that last lap.",
    ],
    "filler_laps_left": [
        "{left} laps to go, {a} leads.",
        "{left} laps remaining. {a} is in control so far.",
    ],
    "filler_quali_time": [
        "{left} left in the session, {a} on provisional pole with {time}.",
        "{left} remaining. {a} holds the top spot, {time}.",
    ],
    "filler_quali_gap": [
        "{b} needs to find {gap} to take pole.",
        "{gap} separates {a} and {b} at the top.",
    ],
    "quali_manual": [
        "{a} gets a lap added by hand. Hand-counted laps have no time, so they can't count for pole.",
        "A lap added by hand for {a}. No lap time on that one.",
    ],
    "filler_quali_manual": [
        "Only hand-counted laps so far, so no lap times for pole yet.",
        "The laps so far were added by hand. We need timed laps for the order.",
    ],
    "filler_quali_none": [
        "Still waiting for the first timed laps.",
        "No times on the board yet.",
    ],
}


@dataclass(frozen=True)
class Level:
    """RC-22: how much the commentators talk. Critical and high moments are always called."""

    fill_after: Optional[float]  # quiet spell before a filler line; None: no fillers
    follow_up: float  # chance the expert adds to a big moment
    normal_gap: Optional[float]  # an ordinary line needs this long since the last line; None: never
    lap_every: int  # call the leader's lap every n laps (0: only two to go and the final lap)


LEVELS = {
    "quiet": Level(fill_after=None, follow_up=0.0, normal_gap=None, lap_every=0),
    "normal": Level(fill_after=25.0, follow_up=0.3, normal_gap=10.0, lap_every=3),
    "chatty": Level(fill_after=FILL_AFTER_S, follow_up=EXPERT_FOLLOW_UP, normal_gap=0.0, lap_every=1),
}
DEFAULT_LEVEL = "normal"


@dataclass(frozen=True)
class Line:
    id: int
    speaker: str
    text: str
    priority: int
    time: float

    def to_dict(self) -> dict:
        return {"id": self.id, "speaker": self.speaker, "text": self.text, "priority": self.priority}


def surname(car: Car) -> str:
    parts = car.driver_name.split()
    return parts[-1] if parts else car.driver_code


def lap_text(t: Optional[float]) -> str:
    return "" if t is None else f"{t:.2f}"


def gap_text(seconds: Optional[float]) -> str:
    """Spoken gaps: tenths under a second, seconds above."""
    if seconds is None:
        return ""
    if seconds < 0.05:
        return "less than a tenth"
    if seconds < 0.95:
        tenths = max(1, round(seconds * 10))
        return "one tenth" if tenths == 1 else f"{NUMBERS[tenths]} tenths"
    return f"{seconds:.1f} seconds"


def clock_text(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    if seconds >= 60:
        minutes, rest = divmod(seconds, 60)
        word = "minute" if minutes == 1 else "minutes"
        return f"{minutes} {word}" if rest == 0 else f"{minutes} {word} {rest} seconds"
    return f"{seconds} seconds"


def _time_gap(row: StandingRow) -> Optional[float]:
    return row.gap.seconds if row.gap is not None and row.gap.kind is GapKind.TIME else None


class Commentator:
    def __init__(
        self,
        cars: Sequence[Car],
        session_type: SessionType,
        total_laps: Optional[int] = None,
        duration_s: Optional[float] = None,
        jump_start_penalty_s: float = 5.0,
        track_length_m: float = 0.0,
        rng: Optional[random.Random] = None,
        level: Callable[[], str] = lambda: DEFAULT_LEVEL,
    ) -> None:
        self._level = level
        self.cars = {c.id: c for c in cars}
        self.session_type = session_type
        self.total_laps = total_laps
        self.duration_s = duration_s
        self.penalty = jump_start_penalty_s
        self.track_length_m = track_length_m
        self._rng = rng or random.Random()
        self._lines: deque[Line] = deque(maxlen=KEEP_LINES)
        self._next_id = 1
        self._bags: dict[str, list[int]] = {}
        self._last_pick: dict[str, int] = {}
        self._last_line_at = float("-inf")
        self._prev: Optional[SessionSnapshot] = None
        self._lead_gaps: list[float] = []
        self._flag_winner: Optional[str] = None
        self._filler_turn = 0
        self._manual_said: set[str] = set()
        self._new: list[Line] = []

    # ----- output -------------------------------------------------------------

    def recent(self, count: int = 8) -> list[dict]:
        return [line.to_dict() for line in list(self._lines)[-count:]]

    def _name(self, car_id: Optional[str]) -> str:
        car = self.cars.get(car_id or "")
        return surname(car) if car else ""

    def _pick(self, key: str) -> str:
        """Each line of a situation in turn, in shuffled order, never the same twice running."""
        options = TEMPLATES[key]
        bag = self._bags.get(key)
        if not bag:
            bag = list(range(len(options)))
            self._rng.shuffle(bag)
            if len(bag) > 1 and bag[-1] == self._last_pick.get(key):
                bag[0], bag[-1] = bag[-1], bag[0]
            self._bags[key] = bag
        index = bag.pop()
        self._last_pick[key] = index
        return options[index]

    @property
    def level(self) -> Level:
        return LEVELS.get(self._level(), LEVELS[DEFAULT_LEVEL])

    def _say(self, speaker: str, key: str, priority: int, now: float, follow_up: bool = False, **values) -> bool:
        """Add a line, unless the level says it's too soon for something this ordinary (RC-22).
        A follow-up to a line just said is always allowed."""
        if priority < HIGH and not follow_up and not getattr(self, "_filling", False):
            gap = self.level.normal_gap if priority == NORMAL else self.level.fill_after
            if gap is None or now - self._last_line_at < gap:
                return False
        text = self._pick(key).format(**values)
        line = Line(self._next_id, speaker, text, priority, now)
        self._next_id += 1
        self._lines.append(line)
        self._new.append(line)
        self._last_line_at = now
        return True

    def _maybe(self, chance: Optional[float] = None) -> bool:
        return self._rng.random() < (self.level.follow_up if chance is None else chance)

    # ----- watching -------------------------------------------------------------

    def observe(
        self,
        snap: SessionSnapshot,
        laps: Mapping[str, Sequence[Lap]],
        now: float,
        classification: Optional[Classification] = None,
    ) -> list[Line]:
        """Compare with the last snapshot and return the new lines (RC-02)."""
        self._new = []
        prev = self._prev
        if prev is None:
            self._intro(snap, now)
        elif self.session_type is SessionType.RACE:
            self._race(prev, snap, laps, now, classification)
        else:
            self._qualifying(prev, snap, now)
        if (
            not self._new
            and prev is not None
            and snap.status in (Status.RUNNING, Status.CHEQUERED, Status.OVERTIME)
            and self.level.fill_after is not None
            and now - self._last_line_at >= self.level.fill_after
        ):
            self._filler(snap, laps, now)
        self._prev = snap
        return list(self._new)

    def _intro(self, snap: SessionSnapshot, now: float) -> None:
        rows = snap.rows
        if not rows or snap.status is not Status.READY:
            return
        if self.session_type is SessionType.RACE:
            self._say(LEAD, "race_intro", HIGH, now, laps=self.total_laps or snap.total_laps, a=self._name(rows[0].car_id))
            if len(rows) > 1:
                self._say(EXPERT, "race_intro_grid", NORMAL, now, b=self._name(rows[1].car_id))
        else:
            self._say(LEAD, "quali_intro", HIGH, now, mins=clock_text(self.duration_s or 0), n=len(rows))

    # ----- race ---------------------------------------------------------------

    def _race(self, prev, snap, laps, now, classification) -> None:
        before = {r.car_id: r for r in prev.rows}
        after = {r.car_id: r for r in snap.rows}
        if prev.status is Status.READY and snap.status is Status.SEQUENCE:
            self._say(LEAD, "lights", HIGH, now)
        if prev.status is Status.SEQUENCE and snap.status is Status.READY:
            self._say(LEAD, "aborted", CRITICAL, now)
        if prev.status is Status.SEQUENCE and snap.status is Status.RUNNING:
            self._say(LEAD, "lights_out", CRITICAL, now)
            if self._maybe():
                self._say(EXPERT, "start_expert", NORMAL, now, follow_up=True)
        for car_id, row in after.items():
            old = before.get(car_id)
            if old is None:
                continue
            if row.jump_start and not old.jump_start:
                pen = f"{self.penalty:g}"
                self._say(LEAD, "jump_start", CRITICAL, now, a=self._name(car_id), pen=pen)
                if self._maybe():
                    self._say(EXPERT, "jump_start_expert", NORMAL, now, follow_up=True, a=self._name(car_id))
            if row.dnf and not old.dnf:
                self._say(LEAD, "dnf", CRITICAL, now, a=self._name(car_id))

        racing = (Status.RUNNING, Status.CHEQUERED)
        if prev.status in racing and snap.status in racing + (Status.FINISHED,):
            corrected = any(
                r.car_id in before and (r.laps < before[r.car_id].laps or (r.laps > before[r.car_id].laps and r.last_lap_manual))
                for r in snap.rows
            )
            if corrected:
                self._say(LEAD, "race_control", NORMAL, now)  # RC-07: a hand correction is not racing
            else:
                self._overtakes(prev, snap, now)
                self._lapped(before, after, snap, now)
                self._laps_done(prev, snap, before, after, laps, now)
                self._lap_calls(prev, snap, now)

        if snap.final_lap and not prev.final_lap:
            self._lap_call("final_lap", snap, now, CRITICAL)
        if snap.chequered and not prev.chequered and snap.rows:
            self._flag_winner = snap.rows[0].car_id
            self._say(LEAD, "chequered", CRITICAL, now, a=self._name(self._flag_winner))
            if self._maybe():
                self._say(EXPERT, "chequered_expert", NORMAL, now, follow_up=True, a=self._name(self._flag_winner))
        if snap.status is Status.FINISHED and prev.status is not Status.FINISHED and classification is not None:
            self._race_result(classification, now)
        if snap.status is Status.CANCELLED and prev.status is not Status.CANCELLED:
            self._say(LEAD, "cancelled", HIGH, now)

    def _overtakes(self, prev, snap, now) -> None:
        old = [r.car_id for r in prev.rows if not r.dnf]
        new = [r.car_id for r in snap.rows if not r.dnf]
        rows = {r.car_id: r for r in snap.rows}
        for i, car_id in enumerate(new):
            if car_id not in old:
                continue
            passed = [b for b in new[i + 1 :] if b in old and old.index(b) < old.index(car_id)]
            if not passed:
                continue
            victim = min(passed, key=old.index)  # the car it was right behind
            a, b = self._name(car_id), self._name(victim)
            if rows[car_id].position == 1:
                self._say(LEAD, "takes_lead", CRITICAL, now, a=a, b=b)
            else:
                self._say(LEAD, "overtake", CRITICAL, now, a=a, b=b, pos=rows[car_id].position)
            mine, theirs = rows[car_id].last_lap, rows[victim].last_lap
            if self._maybe():
                if mine is not None and theirs is not None and theirs - mine >= 0.1:
                    self._say(EXPERT, "overtake_expert_pace", NORMAL, now, follow_up=True, a=a, b=b, gap=gap_text(theirs - mine))
                else:
                    self._say(EXPERT, "overtake_expert", NORMAL, now, follow_up=True, a=a, b=b)

    def _lapped(self, before, after, snap, now) -> None:
        leader = snap.rows[0].car_id if snap.rows else None
        for car_id, row in after.items():
            old = before.get(car_id)
            if old is None or row.dnf or row.gap is None:
                continue
            was_lapped = old.gap is not None and old.gap.kind is GapKind.LAPS
            if row.gap.kind is GapKind.LAPS and not was_lapped:
                self._say(LEAD, "lapped", HIGH, now, a=self._name(leader), b=self._name(car_id))

    def _laps_done(self, prev, snap, before, after, laps, now) -> None:
        fl, old_fl = snap.fastest_lap, prev.fastest_lap
        fastest_new = fl is not None and (old_fl is None or fl.time != old_fl.time or fl.car_id != old_fl.car_id)
        if fastest_new:
            key = "first_fastest" if old_fl is None else "fastest_lap"
            self._say(LEAD, key, HIGH, now, a=self._name(fl.car_id), time=lap_text(fl.time))
            speed = self._speed(fl.time)
            if self._maybe():
                if speed is not None:
                    self._say(EXPERT, "lap_speed", NORMAL, now, follow_up=True, speed=speed)
                elif old_fl is not None:
                    self._say(EXPERT, "fastest_expert", NORMAL, now, follow_up=True)
        for car_id, row in after.items():
            old = before.get(car_id)
            if old is None or row.laps <= old.laps or row.last_lap_manual or row.last_lap is None:
                continue
            if fastest_new and fl.car_id == car_id:
                continue
            if row.last_lap_color is LapColor.GREEN and row.laps >= 2:
                self._say(LEAD, "personal_best", NORMAL, now, a=self._name(car_id), time=lap_text(row.last_lap))
            elif row.best_lap and row.laps >= 2 and row.last_lap > row.best_lap * SLOW_LAP:
                self._say(EXPERT, "slow_lap", NORMAL, now, a=self._name(car_id), loss=gap_text(row.last_lap - row.best_lap))

    def _lap_calls(self, prev, snap, now) -> None:
        if snap.status is not Status.RUNNING or snap.current_lap == prev.current_lap or snap.final_lap:
            return
        if not snap.total_laps or snap.current_lap < 2:
            return
        gap = _time_gap(snap.rows[1]) if len(snap.rows) > 1 and not snap.rows[1].dnf else None
        trend = None
        if gap is not None:
            if self._lead_gaps and self._lead_gaps[-1] - gap >= GAP_TREND_S:
                trend = "closing"
            elif self._lead_gaps and gap - self._lead_gaps[-1] >= GAP_TREND_S:
                trend = "pulling_away"
            self._lead_gaps.append(gap)
        every = self.level.lap_every
        if snap.current_lap == snap.total_laps - 1:
            self._lap_call("two_to_go", snap, now, HIGH)
        elif trend:
            self._lap_call(trend, snap, now, NORMAL, speaker=EXPERT if trend == "closing" else LEAD)
        elif every and (snap.current_lap - 1) % every == 0:
            self._lap_call("lap_call", snap, now, NORMAL)

    def _lap_call(self, key: str, snap, now, priority, speaker: str = LEAD) -> None:
        rows = snap.rows
        if not rows:
            return
        leader = rows[0]
        second = rows[1] if len(rows) > 1 and not rows[1].dnf else None
        gap = _time_gap(second) if second is not None else None
        if gap is None and key in ("lap_call", "two_to_go", "final_lap"):
            if key == "lap_call":
                self._say(speaker, "lap_call_alone", priority, now, lap=snap.current_lap, total=snap.total_laps,
                          a=self._name(leader.car_id), time=lap_text(leader.last_lap) or "not set")
            else:
                self._say(speaker, f"{key}_alone", priority, now, a=self._name(leader.car_id))
            return
        if gap is None:
            return
        self._say(speaker, key, priority, now, lap=snap.current_lap, total=snap.total_laps,
                  a=self._name(leader.car_id), b=self._name(second.car_id), gap=gap_text(gap))

    def _race_result(self, c: Classification, now) -> None:
        winner = c.winner_car_id
        if winner and self._flag_winner and winner != self._flag_winner:
            self._say(LEAD, "penalty_winner", CRITICAL, now, a=self._name(winner))
        classified = [r.car_id for r in c.rows]
        if len(classified) >= 3:
            self._say(EXPERT, "podium_three", NORMAL, now, follow_up=True, b=self._name(classified[1]), c=self._name(classified[2]))
        elif len(classified) == 2:
            self._say(EXPERT, "podium", NORMAL, now, follow_up=True, b=self._name(classified[1]))

    def _speed(self, lap_time: Optional[float]) -> Optional[str]:
        if not lap_time or self.track_length_m <= 0:
            return None
        return f"{self.track_length_m / lap_time * 3.6:.1f}"

    # ----- qualifying ----------------------------------------------------------

    def _qualifying(self, prev, snap, now) -> None:
        if prev.status is Status.READY and snap.status is Status.RUNNING:
            self._say(LEAD, "quali_start", CRITICAL, now)
        if snap.time_left is not None and prev.time_left is not None:
            for mark in TIME_MARKS:
                if prev.time_left > mark >= snap.time_left and snap.status is Status.RUNNING:
                    self._say(LEAD, f"quali_time_{mark}", NORMAL, now)
        if prev.status is Status.RUNNING and snap.status is Status.OVERTIME:
            self._say(LEAD, "quali_flag", HIGH, now)
        before = {r.car_id: r for r in prev.rows}
        for row in snap.rows:
            old = before.get(row.car_id)
            if old is not None and row.laps > old.laps and row.last_lap_manual and row.car_id not in self._manual_said:
                self._manual_said.add(row.car_id)  # RC-15: say it once per car, not on every press
                self._say(LEAD, "quali_manual", NORMAL, now, a=self._name(row.car_id))
        pole_before = prev.rows[0].car_id if prev.rows and prev.rows[0].best_lap is not None else None
        pole_time = snap.rows[0].best_lap if snap.rows else None
        for row in snap.rows:
            old = before.get(row.car_id)
            if row.best_lap is None or old is None or (old.best_lap is not None and row.best_lap >= old.best_lap - 1e-9):
                continue
            a = self._name(row.car_id)
            if row.position == 1:
                second = snap.rows[1] if len(snap.rows) > 1 and snap.rows[1].best_lap is not None else None
                gap = gap_text(second.best_lap - row.best_lap) if second else ""
                if pole_before is None:
                    self._say(LEAD, "quali_benchmark", HIGH, now, a=a, time=lap_text(row.best_lap))
                elif pole_before == row.car_id:
                    self._say(LEAD, "quali_improve_pole", HIGH, now, a=a, time=lap_text(row.best_lap), gap=gap or "a clear margin")
                else:
                    old_pole = before[pole_before]
                    margin = gap_text(old_pole.best_lap - row.best_lap) if old_pole.best_lap else "some"
                    self._say(LEAD, "quali_new_pole", CRITICAL, now, a=a, b=self._name(pole_before), time=lap_text(row.best_lap), gap=margin)
            elif pole_time is not None:
                self._say(LEAD, "quali_off_pole", NORMAL, now, a=a, time=lap_text(row.best_lap), pos=row.position,
                          gap=gap_text(row.best_lap - pole_time))
        if snap.status is Status.FINISHED and prev.status is not Status.FINISHED and snap.rows and snap.rows[0].best_lap:
            pole = snap.rows[0]
            self._say(LEAD, "quali_pole", CRITICAL, now, a=self._name(pole.car_id), time=lap_text(pole.best_lap))
            if len(snap.rows) > 1 and snap.rows[1].best_lap:
                self._say(EXPERT, "quali_pole_expert", NORMAL, now, follow_up=True, b=self._name(snap.rows[1].car_id),
                          gap=gap_text(snap.rows[1].best_lap - pole.best_lap))

    # ----- quiet moments (RC-09) ------------------------------------------------

    def _filler(self, snap, laps, now) -> None:
        options: list[Callable[[], bool]] = (
            [self._fill_battle, self._fill_consistent, self._fill_speed, self._fill_laps_left]
            if self.session_type is SessionType.RACE
            else [self._fill_quali_time, self._fill_quali_gap]
        )
        self._filling = True
        try:
            self._fill_one(options, now, snap, laps)
        finally:
            self._filling = False

    def _fill_one(self, options, now, snap, laps) -> None:
        for k in range(len(options)):
            choice = options[(self._filler_turn + k) % len(options)]
            if choice(snap, laps, now):
                self._filler_turn = (self._filler_turn + k + 1) % len(options)
                return
        self._last_line_at = now  # nothing worth saying: wait another quiet spell

    def _fill_battle(self, snap, laps, now) -> bool:
        if len(snap.rows) < 2 or snap.rows[1].dnf:
            return False
        gap = _time_gap(snap.rows[1])
        if gap is None:
            return False
        key = "filler_close" if gap < 1.0 else "filler_gap"
        self._say(EXPERT, key, FILLER, now, a=self._name(snap.rows[0].car_id), b=self._name(snap.rows[1].car_id), gap=gap_text(gap))
        return True

    def _fill_consistent(self, snap, laps, now) -> bool:
        for row in snap.rows:
            timed = [lap.time for lap in laps.get(row.car_id, ()) if not lap.manual][-3:]
            if len(timed) == 3 and max(timed) - min(timed) <= 0.25:
                self._say(EXPERT, "filler_consistent", FILLER, now, a=self._name(row.car_id), spread=gap_text(max(timed) - min(timed)))
                return True
        return False

    def _fill_speed(self, snap, laps, now) -> bool:
        for row in snap.rows:
            speed = self._speed(row.last_lap) if not row.last_lap_manual else None
            if speed is not None:
                self._say(EXPERT, "filler_speed", FILLER, now, a=self._name(row.car_id), speed=speed)
                return True
        return False

    def _fill_laps_left(self, snap, laps, now) -> bool:
        if not snap.total_laps or not snap.rows or snap.status is not Status.RUNNING:
            return False
        left = snap.total_laps - snap.current_lap + 1
        if left < 3:
            return False
        self._say(LEAD, "filler_laps_left", FILLER, now, left=left, a=self._name(snap.rows[0].car_id))
        return True

    def _fill_quali_time(self, snap, laps, now) -> bool:
        if snap.status is not Status.RUNNING or snap.time_left is None:
            return False
        pole = snap.rows[0] if snap.rows else None
        if pole is None or pole.best_lap is None:
            hand_only = any(r.laps > 0 for r in snap.rows)
            self._say(EXPERT, "filler_quali_manual" if hand_only else "filler_quali_none", FILLER, now)
            return True
        self._say(LEAD, "filler_quali_time", FILLER, now, left=clock_text(snap.time_left), a=self._name(pole.car_id),
                  time=lap_text(pole.best_lap))
        return True

    def _fill_quali_gap(self, snap, laps, now) -> bool:
        if len(snap.rows) < 2 or snap.rows[0].best_lap is None or snap.rows[1].best_lap is None:
            return False
        self._say(EXPERT, "filler_quali_gap", FILLER, now, a=self._name(snap.rows[0].car_id), b=self._name(snap.rows[1].car_id),
                  gap=gap_text(snap.rows[1].best_lap - snap.rows[0].best_lap))
        return True
