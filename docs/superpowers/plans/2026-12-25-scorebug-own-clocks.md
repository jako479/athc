# Scorebug Own Clocks Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The scorebug runs its own game clock and play clock, so the game's field clocks can be switched off.

**Architecture:** `RunningClock` counts by itself between two score screens; `GameReader` tells it what each frame is. Two new reads of the score screen feed it: the play clock, and whether the offense has called. A new module, `snap.py`, tells the snap from the players' movement. The field clocks are only read behind one constant, `USE_FIELD_CLOCKS`, which is off.

**Tech Stack:** Python 3.13, OpenCV, numpy, pytest, ruff, pyright, uv.

**Spec:** `docs/superpowers/specs/2026-12-25-scorebug-own-clocks-design.md`

## Global Constraints

- The owner is asked nothing. Where the spec leaves a detail open, take what is closest to today's code and to the spec, and list the choice in the report.
- No research: no reading or measuring of a whole recording. Test pictures are `tests/unit/scorebug/data/frames`, `tests/unit/scorebug/data/clips` and made-up pictures.
- `USE_FIELD_CLOCKS = False`. It guards one call in `reader.py`. Field clocks never tell the snap, the kick or the field.
- A field second is 700 ms, a normal scoreboard second 833 ms. Every span of time scales with `pace / 0.7`.
- Tests first. Every limit gets a test at the limit and one past it; a range gets min, min-1, max, max+1.
- A golden's expected result is never changed to make a test pass. Only the tests named in Task 6 are replaced, because the spec replaces their rule.
- The four checks, from the worktree's root, one command per call: `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`. A single test is run with `--no-cov`.
- Every text file is UTF-8 with CRLF line endings and a final newline.
- Commit messages are one line, no body, and never mention an AI tool. No trailers.
- Work only on the branch `scorebug-own-clocks-85159c`. Never commit to main. Do not merge.
- Comments say why, not what. Every measured limit has its numbers beside its constant.

## Review Focus

1. **A paused video before the snap.** The clocks run on; the next score screen must set them right, and nothing may crash or go below 0.
2. **The browser paints each video frame twice.** Frames that are the same picture must change no clock, tell no snap and end no burst.
3. **The game's own window stands still and sends no frames.** The time and the play clock on the display must still go down.
4. **A score screen whose clock or play clock cannot be read,** as in a bad stream. Our clock must not jump back, and no wrong number may show.
5. **A long gap between two frames,** as when another tab was in front. No snap, no kick, no wild count during a play.

---

### Task 1: Golden clips and reference pictures

**Files:**
- Create: `tests/unit/scorebug/data/clips/two_plays.mp4`, `tests/unit/scorebug/data/clips/try.mp4`, `tests/unit/scorebug/data/clips/two_minute_warning.mp4`, `tests/unit/scorebug/data/clips/README.md`
- Create: `src/athc/scorebug/images/ready_lit.png`, `src/athc/scorebug/images/ready_dark.png`
- Modify: `.gitattributes`, `tests/unit/scorebug/conftest.py`

**Interfaces:**
- Produces: fixture `clip(name: str) -> list[Image]`, the frames of `tests/unit/scorebug/data/clips/<name>.mp4` in color, read once a session; constant `CLIP_FRAME = 1 / 30`.

- [ ] **Step 1:** The clips are cut from 48W1 Broncos @ Vikings without encoding them again, and each frame is the recording's own: `two_plays` is frames 1080 to 1858, `try` 8640 to 8983, `two_minute_warning` 56880 to 57368. The two pictures are the words of the home team's button (lit) and the visitors' (dark) in frame 8760: 100 x 13 pixels at (500, 403) and (500, 84).
- [ ] **Step 2:** Add `*.mp4 binary` to `.gitattributes`.
- [ ] **Step 3:** Write `tests/unit/scorebug/data/clips/README.md`: for each clip, the recording's frame number of its first frame, and the table of what it shows: the score screens with their clocks, the first field frame with the field's own clocks, the snap frames, the referee.
- [ ] **Step 4:** Add the `clip` fixture to `tests/unit/scorebug/conftest.py`.
- [ ] **Step 5:** Commit: `scorebug: golden clips and button pictures for its own clocks`.

### Task 2: Read the play clock and the offense's button

**Files:**
- Modify: `src/athc/scorebug/video/scoreboard.py` (`HIGHEST`, `LOOKS`, `TINY`), `src/athc/scorebug/video/situation.py`
- Test: `tests/unit/scorebug/test_situation.py`

**Interfaces:**
- Produces: `read_board_play_clock(strip: Image) -> int | None`; `read_call(frame: Image, picture: Picture, away_has_ball: bool | None) -> bool | None`; constants `BOARD_PLAY_CLOCK_PLACE = 599, 275`, `MIN_BOARD_PLAY_CLOCK_MATCH = 0.60`, `MIN_BOARD_PLAY_CLOCK_LEAD = 0.20`, `CALL_BUTTONS = {True: (500, 84), False: (500, 403)}`, `MIN_DARK_MATCH = 0.80`, `MIN_LIT_MATCH = 0.55`.

- [ ] **Step 1: Failing tests, on goldens written down by eye.**
  - Play clock of the test frames: 40 on `extra_point_13_6`, `extra_point_6_0`, `faint_down_7_6`, `one_frame_14_3`, `try_defense_18_20`, `try_kicks_13_6`, `try_pressed_13_6`, `two_point_18_12`; 39 on `final_28_14`, `goal_to_go`; 34 on `final_18_21`. None on the empty boxes: `late_seconds_14_41`, `one_frame_7_0`, `score_18_14`, `unread_down_0_0`, `unread_down_28_14`, `half_drawn_7_3`, `half_drawn_15_6`, the three `overtime` frames. `timeouts_3_1` says 40 and `kickoff_7_6` a dim 40, both too faint: None or 40, never another number.
  - At player sizes 1.25, 1.5 and 2.25 and in the bad stream: the right number or None, never another.
  - Clips: frame 1236 None, 1237 is 40, 1620 is 34, 1655 is 24, 57077 is 12, 57152 is 40. On every frame of the racing score screens (1593 to 1658, where it is the game clock minus 841, and 56975 to 57077, minus 111): right or None.
  - Limits: a read at match 0.60 and lead 0.20 counts; 0.59 or 0.19 does not (`monkeypatch` `read_number`).
  - Button, visitors then home: dark, dark on `extra_point_13_6`, `kickoff_7_6`, `try_defense_18_20`, `two_point_18_12`; dark, lit on `final_18_21`, `extra_point_6_0`; lit, lit on `timeouts_3_1`, `try_pressed_13_6`, `one_frame_7_0`, `score_18_14`, `overtime_1st_down`, `half_drawn_7_3`. The same at the three sizes and in the bad stream. `away_has_ball=None` gives None. Clips: frame 8748 lit, 8749 to 8781 dark for the visitors.
  - Limits: dark at 0.80, not at 0.79; lit at 0.55, None at 0.54 (`monkeypatch` `best_match`).
- [ ] **Step 2:** Run them; they fail on the missing names.
- [ ] **Step 3:** Implement. The new kind `"board play clock"` is drawn as `"to go"`, highest 45, and is in `TINY`.
- [ ] **Step 4:** Run them; they pass.
- [ ] **Step 5:** Commit: `scorebug: read the play clock and the offense's call off the score screen`.

### Task 3: The snap

**Files:**
- Create: `src/athc/scorebug/snap.py`
- Test: `tests/unit/scorebug/test_snap.py`

**Interfaces:**
- Consumes: `screens.cut_view`, `screens.CHANGED_BY`.
- Produces: `class SnapWatcher` with `reset() -> None` and `see(view: Image, now: float, stretch: float = 1.0) -> bool`; `count_starts(fresh: Image) -> int`; constants `MANY = 5`, `QUIET = 1.5`, `RECENT = 0.27`, `SETTLING = 1 / 3`, `MIN_SPOT = 60`, `MIN_ROWS = 9`, `PLAYER_WIDTH = 24`.

- [ ] **Step 1: Failing tests.**
  - `count_starts` on made-up masks: a spot of 60 pixels counts and one of 59 does not (after thickening); 9 rows count, 8 do not; a spot counts once per 24 pixels of width (36 wide is 2, 35 is 1); anything under 3 rows high is dropped before (in `see`).
  - `see` on made-up views of players as bright blocks: 5 starting at once after a first burst is the snap, 4 is not; a second burst 1.5 s after the last busy frame is the same burst, just past 1.5 s is a new one; the first burst is never the snap; a player who moved there within 0.27 s does not count again, just past 0.27 s he does; a frame within the first third of a second is not looked at, one at it is; `stretch=2` doubles all three spans; `reset` starts over; after a snap nothing more is told; the same view twice changes nothing.
  - Goldens: on `two_plays` the snap is told on frames 1458 and 1831 and on no other; on `try` on 8962; on `two_minute_warning` none before the referee at 57136, and 57343 after. The watcher sees the frames that are the field and is reset on the others, as the reader will do.
- [ ] **Step 2:** Run; fail.
- [ ] **Step 3:** Implement as in the spec's section "The snap". Masks are kept with their times; `round` is Python's.
- [ ] **Step 4:** Run; pass.
- [ ] **Step 5:** Commit: `scorebug: tell the snap from the players that start to move`.

### Task 4: The clock

**Files:**
- Modify: `src/athc/scorebug/video/clock.py`
- Test: `tests/unit/scorebug/test_clock.py` (its first part, the `Video` class and the tests that use it, is rewritten for the new interface; the reader's part moves in Task 6)

**Interfaces:**
- Produces, on `RunningClock`: `measures: bool`; `pace -> float`; `stretch -> float`; `open_scoreboard(now)`; `see_scoreboard(play, game_left, play_left, now)`; `leave_scoreboard(now, dark_for: float)`; `see_field(now, *, is_moving, is_over, snapped=False, kicked=False, two_minute_time=False)`; `see_field_clocks(game_left: int, play_left: int | None, now)`; `gone(now) -> int`; `play_clock(now) -> int | None`; `is_running -> bool`; `expect_kick()`, `play`, `kick_due`, `watches_for_kick`, `is_counting` as today.
- Constants: `FIELD_SECOND = 0.7`, `BOARD_SECOND = 0.833`, `RACING_BELOW = 0.38`, `INSTANT = 0.35`, `STILL_TICKING = 1.5`, `CALL_SECONDS = 6`, `LOWEST_AFTER_CALL = 12`; `TICKS_KEPT`, `TICKS_NEEDED`, `LONGEST_TICK`, `LONGEST_STEP`, `TWO_MINUTE_DELAY` unchanged.

- [ ] **Step 1: Failing tests,** one group per goal.
  - Pace: 0.7 with nothing measured; with `measures` off, never anything else; normal scoreboard ticks of 0.833 give 0.7 and of 0.4165 give 0.35; a tick of 0.38 counts and 0.379 does not; racing ticks of 0.12 and 0.176 never count; 2 ticks needed; a tick of `LONGEST_TICK` counts, one past it does not; both clocks' ticks count; the field clocks' ticks count as they are, only through `see_field_clocks`.
  - Running: up 0.35 s is stopped, just past it and ticking is running; last tick 1.5 scoreboard seconds ago is running, just past is stopped; never ticked is stopped; a kick due is stopped.
  - Taking off: never dark 6; dark for 1, 5, 6, 7 scoreboard seconds gives 5, 1, 0, 0; 0.99 of one still 6; play clock 40 to 34, 18 to 12, 17 to 12, 12 to 12, 11 to 11; the game clock loses the same if it runs and nothing if not; no play clock read, the game clock loses the full 6.
  - Before the snap: a running clock counts by time, moving or not; a stopped one does not; the play clock counts to 0 and stays; at double `pace` half as fast.
  - Snap, play, end: as today's tests of the count during a play, with `snapped=True` in place of the clock leaving; a stopped clock starts at the snap; the play clock is None after it; the end of the play stops the count; a snap after a play with no score screen starts it again.
  - Kick and try: today's tests, kept.
  - A score screen where nothing was read changes nothing.
  - `see_field_clocks` sets both clocks.
- [ ] **Step 2:** Run; fail.
- [ ] **Step 3:** Implement as in the spec's section "The clocks".
- [ ] **Step 4:** Run; pass.
- [ ] **Step 5:** Commit: `scorebug: a clock that counts by itself between two score screens`.

### Task 5: Quarter and time in the tracker

**Files:**
- Modify: `src/athc/scorebug/video/situation.py` (`SituationTracker`)
- Test: `tests/unit/scorebug/test_situation.py`

**Interfaces:**
- Produces: `SituationTracker()` starts with `quarter=1`, `seconds_left=LONGEST_QUARTER`; `start_after_toss(away_kicks: bool | None) -> None`; `end_quarter() -> None`; `see_time(seconds_left: int | None) -> None`.

- [ ] **Step 1: Failing tests.** A new tracker is at the 1st quarter, 15:00. A coin toss sets 3 timeouts each, no down and the kicker's ball, and leaves the quarter and the time. `end_quarter` gives 15:00 and the next quarter; from the 4th it gives overtime, from overtime it stays; with no quarter known it gives 15:00 only. The same 0:00: after `end_quarter`, an `update` that says the old quarter and 0:00 again, then `end_quarter`, gives the same next quarter, not one more; so does a second `end_quarter` with nothing between. A time of 1 or 899 seen in between forgets it; 0 and 900 do not.
- [ ] **Step 2:** Run; fail.
- [ ] **Step 3:** Implement. The two old tests of the coin toss raising the quarter are replaced by the ones above.
- [ ] **Step 4:** Run; pass.
- [ ] **Step 5:** Commit: `scorebug: the quarter turns at 0:00, not at the coin toss`.

### Task 6: The reader and the watcher

**Files:**
- Modify: `src/athc/scorebug/video/reader.py`, `src/athc/scorebug/video/watcher.py`
- Test: `tests/unit/scorebug/test_reader.py` (new: the `Field` class and its tests move here from `tests/unit/scorebug/test_clock.py`), `tests/unit/scorebug/test_toss.py`, `tests/unit/scorebug/test_screens.py`, `tests/unit/scorebug/test_watcher.py`

**Interfaces:**
- Consumes: everything Tasks 2 to 5 produce.
- Produces: `reader.USE_FIELD_CLOCKS = False`; `GameReader.on_field: bool`; `GameReader.play_clock` and `seconds_left` worked out at the time they are asked for.

- [ ] **Step 1: Failing tests.**
  - Goldens, the three clips read frame by frame at 1/30 s, with `measures` on and off:
    - `two_plays`: 14:50 and no play clock before frame 1238; 14:50 and 34 at 1239; 14:50 and 24 at 1457; `after_snap` from 1458; 14:41 read at 1594; running after 1658; at 1830 within one second of the field's own 14:10 and 9; `after_snap` from 1831; the pace still 0.7.
    - `try`: 7:19 throughout, no play clock on the field, `after_snap` from 8962, a kick due.
    - `two_minute_warning`: 2:03 and 12 at 57078; no snap before the referee; at 57136 within one second of 2:00 and 9, and it stays; 2:00 and 34 at 57154; `after_snap` from 57343.
  - With `USE_FIELD_CLOCKS` on (`monkeypatch`): the display follows the field clocks of `two_plays` exactly while they show, and the snap frames are the same.
  - With it off, `read_field_clock` and `read_play_clock` are never called.
  - 0:00: a play that ends at 0:00 turns the quarter once; the referee and then the report do not turn it twice; a try's score screen at 0:00 and its end lead to the same quarter.
  - A score screen with an unreadable clock keeps our counted time.
  - The Review Focus list: frames painted twice; no frames for a while before the snap; a long gap during a play.
  - Replaced, because the spec replaces their rule: `test_knows_the_snap`, `test_no_snap_while_the_play_clock_shows`, `test_no_snap_while_the_video_is_paused`, the `play_clock` tests of the field, and every use of `field.watch(<clock>, ...)` to end a state (`test_the_snap_counts_until_the_new_down`, `test_the_report_is_over_when_the_game_goes_on`) in `tests/unit/scorebug/test_clock.py`; `test_the_second_half_keeps_the_score_and_adds_a_quarter`, `test_overtime_follows_the_4th_quarter`, `test_a_coin_toss_adds_its_quarter_once` in `tests/unit/scorebug/test_toss.py`; `test_a_break_lasts_until_the_next_scoreboard`, `test_a_coin_toss_that_is_not_read_keeps_the_break` in `tests/unit/scorebug/test_screens.py`.
- [ ] **Step 2:** Run; fail.
- [ ] **Step 3:** Implement as in the spec's sections "The reader" and "The watcher".
- [ ] **Step 4:** Run the whole suite; pass.
- [ ] **Step 5:** Commit: `scorebug: run its own clocks; the field clocks behind a constant, off`.

### Task 7: Docs

**Files:**
- Modify: `docs/design/scorebug.md`, `README.md`, `docs/usage/scorebug.txt`, `TODO.md`, `tests/unit/scorebug/data/frames/README.md`

- [ ] **Step 1:** Read each end to end and change what the work affects: how the time, the play clock, the snap, the kick, the coin toss and the comeback of the score work now, and the limits.
- [ ] **Step 2:** Run the four checks.
- [ ] **Step 3:** Commit: `scorebug: docs for its own clocks`.

### Task 8: Review

- [ ] **Step 1:** One fresh reviewer, on Opus at high effort, reads the whole branch against the spec and this plan's Review Focus.
- [ ] **Step 2:** Fix every finding that should be fixed, with a test for each; run the four checks; commit.
