# Race Commentator: Requirements and Design

## Decisions (user, 2026-12-01)
| Question | Answer |
|---|---|
| Output | A: spoken voice plus a text line on the timing screen |
| Wording | A to begin with: built-in phrases, no AI model (free, offline, instant); a cloud model can be added later |
| Language | English |
| How chatty | B: key moments plus regular updates (gaps, lap times, speeds) |
| Commentators | B: two, a lead commentator and an expert |
| Sessions | B: races and qualifying |

## Requirements
- **RC-01** Every session gets a commentator; nothing to set up.
- **RC-02** The commentator compares each engine snapshot with the previous one (after every event and every 0.1 s tick), so it reacts to what the engine knows, including corrections.
- **RC-03** Race moments: intro and front row, lights on, start aborted, lights out, jump start (with the penalty), overtakes and lead changes, first and fastest lap (with lap speed when a track length is set), personal bests, slow laps, lapping, DNF, lap calls with gap trends (closing, pulling away), two to go, final lap, chequered flag, a winner changed by a penalty, podium, cancelled race.
- **RC-04** Qualifying moments: intro, start, first time, new provisional pole, improvements at the top, improvements off pole with the gap, 60/30/10 seconds left, chequered flag, pole position and the gap of P2.
- **RC-05** Lead commentator calls what happens; the expert adds context (pace difference after an overtake, lap speed, slow laps, gap closing) about half the time after big moments.
- **RC-06** Several lines per situation, used in turn in shuffled order, never the same twice running.
- **RC-07** A hand correction (lap added or removed) is announced as a race control correction, never as an overtake or a lap.
- **RC-08** Numbers are spoken naturally: gaps under a second in tenths, lap times to hundredths, driver surnames.
- **RC-09** After 7 s without a line while running, the expert (or lead) fills in: the battle for the lead, consistency over three laps, last lap speed, laps to go; in qualifying the time left and the gap to pole.
- **RC-10** The browser speaks each new line with its own built-in speech: a British voice for the lead (Daniel on macOS) and a different English voice for the expert (Karen); macOS joke voices are never used.
- **RC-11** Lines are spoken one at a time; a line that has waited too long is dropped (critical 12 s, high 7 s, normal 4.5 s, filler 3 s) and critical lines jump the queue.
- **RC-12** The timing screen shows the last two lines, labelled COMMENTARY and EXPERT.
- **RC-13** "Commentary voice: on/off" button and the C key; the choice is kept in the browser.
- **RC-15** In qualifying, a lap added by hand is explained once per car (it has no time, so it can't count for pole), and the quiet-moment line says the laps so far were hand-counted instead of "no times yet" (seen live on 2026-12-06).
- **RC-14** A page reload mid-race doesn't replay old lines; a new session is spoken from its intro.
- Commentary is never stored in results files and can never stop the timing (errors are swallowed).

## Mac voices (2026-12-06, user chose option 1: free Premium voices)
- **RC-16** On a Mac the server speaks each line with the `say` command from a background thread (Premium and Enhanced voices are often missing from the browser's list). The browser's speech is the fallback when `say` is missing.
- **RC-17** Voices are picked automatically: best quality first (Premium, then Enhanced or download-only voices), a British voice for the lead and another English voice for the expert; otherwise Daniel and Karen. Joke and character voices are never picked.
- **RC-18** Home, Commentary voices: choose each voice (Premium and Enhanced marked with a star) or keep Best available; saved in settings.json.
- **RC-19** Same queue rules as the browser: one line at a time, stale lines dropped, critical lines first; turning the voice off stops the current line at once.
- **RC-20** Test voices speaks one line from each commentator.
- **RC-21** Look for new voices re-reads the list after downloading voices in System Settings.

## Browser voices (2026-12-09, user: the same voice choice on any system)
- **RC-23** Where the server can't speak (no `say`: Windows, Linux), Home, Commentary voices lists the browser's English voices. Natural, Neural, Premium and Enhanced voices are marked with a star and listed first; online voices are labelled. The choice is kept in the browser; Best available keeps the automatic pick of RC-10. Seen on Windows: Edge lists 49 English voices, most of them Natural (online); Chrome lists 6 (Microsoft David, Mark, Zira and three Google online voices).
- **RC-24** Test voices speaks one line from each commentator through the browser's queue (RC-11); Look for new voices re-reads the browser's list.

## How much they talk (2026-12-06, user: "comments are too often")
- **RC-22** Home, Commentary voices, How much they talk: Quiet (only critical and high moments, no fillers, no expert follow-ups), Normal (default: an ordinary line needs 10 s since the last one, fillers after 25 s quiet, lap calls every 3 laps, expert follow-up 30% of the time), Chatty (the first version: fillers after 7 s, every lap, 50%). Expert follow-ups to a line just said are not held back. Takes effect at once. On a steady simulated race of 9 laps: Quiet 4 lines, Normal 9, Chatty 30.

## Design
| Part | File |
|---|---|
| Commentator, templates, spoken numbers | `src/app/commentary.py` |
| One commentator per session, observe before each state push, last 8 lines in the session state | `src/app/session_service.py` |
| Mac speech, voice list, choice and queue | `src/app/voice.py` |
| Strip, voice button, C key, Home voices card, browser speech and its voice choice | `src/app/static/` |

## Later
An optional cloud model could reword the lines (the commentator would still decide what happened and
when); at about 30 lines of 300 tokens per race this is a fraction of a cent per race with a small model.
