# Scorebug Clock Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Take four guesses and timers out of the scorebug's clock: the 20-second cap, the overdue test, the wait after a play report, and the wait for an unreadable play clock.

**Architecture:** Two of the four live in `src/athc/scorebug/video/clock.py` (`RunningClock`, which counts while a play hides the clock) and two in `src/athc/scorebug/video/reader.py` (`GameReader`, which reads each frame). Each goes with its constant, and the tests that pinned the removed limit are replaced by tests of the new behaviour. Nothing else in the scorebug changes.

**Tech Stack:** Python 3.13, pytest, ruff, pyright, uv.

**Spec:** `docs/superpowers/specs/2026-12-23-scorebug-clock-cleanup-design.md`

## Global Constraints

- Not in this change: `KICKOFF_DELAY`, the last-two-minutes kickoff rule, `PAUSED_AFTER`, `SNAP_AFTER`, and anything for a scorebug without field clocks. Leave them exactly as they are.
- The four checks, from the repository root, one command per call, never chained: `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`. All four green before the work is called done. Never run any of them before the first change.
- A single test is run with `--no-cov`, because the coverage floor only holds for the whole suite.
- Tests: the tests named in this plan are replaced on purpose, because the behaviour they pinned is removed. Any other failing test means the code is wrong: never change its expectation; find the cause.
- Every text file is UTF-8 with CRLF line endings and a final newline.
- Commit messages are one line, no body, and never mention an AI tool. No Co-Authored-By trailer.
- Work only on the branch `worktree-scorebug-clock-cleanup`. Never commit to main. Do not merge.
- Comments say why, not what. Docs are very simple and high-level.

## Review Focus

- A play clock that is read again after being counted on: the read value takes over at once. Test in Task 4.
- A play clock at zero that cannot be read for a long time: it stays 0, never negative. Test in Task 4.
- After a play report, the field without a clock for a long time (the rest of the play, the crowd): the report still counts; no timer ends it. Test in Task 3.
- An extra point that lasts long: it still counts nothing, now that there is no cap. Test in Task 1.
- A clock that never ticked since it came back on the field: the count still starts with the play, with nothing carried over. Already pinned by `test_the_clock_coming_back_ends_the_guess`; it must pass unchanged after Task 2.

---

### Task 1: No cap on a play

**Files:**
- Modify: `src/athc/scorebug/video/clock.py` (the `LONGEST_PLAY` constant with its comment; `RunningClock.gone`)
- Test: `tests/unit/scorebug/test_clock.py` (the import of `LONGEST_PLAY`; `test_no_play_is_longer`)

- [ ] **Step 1: Replace `test_no_play_is_longer` with the two tests below**

```python
@pytest.mark.parametrize("seconds", [19, 20, 21, 60])
def test_counts_on_however_long_the_play(video, seconds):
    video.tick(4, 1.0)
    assert video.play(seconds) == seconds


def test_an_extra_point_counts_nothing_however_long(video):
    video.tick(4, 1.0)
    video.clock.see_scoreboard(Play.EXTRA_POINT)
    video.clock.see(video.seconds_left, video.now)
    assert video.play(60) == 0
```

- [ ] **Step 2: Run them to see the cap fail**

Run: `uv run pytest tests/unit/scorebug/test_clock.py -k "however_long" --no-cov`
Expected: `test_counts_on_however_long_the_play` FAILS for 21 and 60 (it counts 20); the other cases pass.

- [ ] **Step 3: Remove the cap**

In `src/athc/scorebug/video/clock.py` delete `LONGEST_PLAY` and its comment, and make `RunningClock.gone` return the whole count, still never below 0. Remove `LONGEST_PLAY` from the import in `tests/unit/scorebug/test_clock.py`.

- [ ] **Step 4: Run the file**

Run: `uv run pytest tests/unit/scorebug/test_clock.py --no-cov`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/athc/scorebug/video/clock.py tests/unit/scorebug/test_clock.py
git commit -m "Count on past twenty seconds of a play"
```

---

### Task 2: No overdue test

**Files:**
- Modify: `src/athc/scorebug/video/clock.py` (the `OVERDUE` constant with its comment; the last branch of the `if self._is_on_field:` block in `RunningClock.miss`)
- Test: `tests/unit/scorebug/test_clock.py` (the import of `OVERDUE`; `test_a_clock_that_stood_still_starts_with_the_play`)

- [ ] **Step 1: Replace `test_a_clock_that_stood_still_starts_with_the_play` with the test below**

```python
@pytest.mark.parametrize(("wait", "gone"), [(1 - FRAME, 0), (1, 1), (3, 3)])
def test_the_second_under_way_goes_on(video, wait, gone):
    # The clock ticked, then the snap came this long after its last tick.
    video.tick(4, 1.0)
    video.now += wait
    video.clock.see(video.seconds_left, video.now)
    video.clock.miss(video.now, is_moving=True, is_over=False)
    assert video.clock.gone == gone
```

- [ ] **Step 2: Run it to see the overdue test fail**

Run: `uv run pytest tests/unit/scorebug/test_clock.py -k "second_under_way" --no-cov`
Expected: FAILS for the wait of 3 (it counts 0); the other two pass.

- [ ] **Step 3: Remove the overdue test**

In `RunningClock.miss`, the branch that carries on from the last tick now applies whenever the game clock ticked since it came back on the field (`ticked_at is not None`), whatever the tick's age. Delete `OVERDUE` and its comment. Remove `OVERDUE` from the import in `tests/unit/scorebug/test_clock.py`.

- [ ] **Step 4: Run the file**

Run: `uv run pytest tests/unit/scorebug/test_clock.py --no-cov`
Expected: all pass, `test_the_clock_coming_back_ends_the_guess` included and unchanged.

- [ ] **Step 5: Commit**

```bash
git add src/athc/scorebug/video/clock.py tests/unit/scorebug/test_clock.py
git commit -m "Carry on from the last tick at the snap, whatever its age"
```

---

### Task 3: The play report counts until the game goes on

**Files:**
- Modify: `src/athc/scorebug/video/reader.py` (the `REPORT_KEPT` constant with its comment; the field `_report_gone_at`; the property `report_up`; the three places that set `_report_gone_at`, in `_read_field` twice and in `_read_strip`)
- Modify: `docs/design/scorebug.md` (step 9)
- Test: `tests/unit/scorebug/test_clock.py` (the import of `REPORT_KEPT`; `test_the_report_counts_a_little_longer`)

**Interfaces:**
- Produces: `GameReader.report_up` keeps its name and type (`bool`). `Watcher.report_up` and `app.py` use it unchanged.

- [ ] **Step 1: Replace `test_the_report_counts_a_little_longer` with the test below**

```python
@pytest.mark.parametrize("later", [0.0, 1.0, 3600.0])
def test_the_report_counts_until_the_game_goes_on(after_report, later):
    after_report.now += later
    assert after_report.game.report_up
    # The field without a clock, such as the rest of the play, changes nothing.
    after_report.watch(None, 1)
    assert after_report.game.report_up
```

- [ ] **Step 2: Run it to see the timer fail**

Run: `uv run pytest tests/unit/scorebug/test_clock.py -k "until_the_game_goes_on" --no-cov`
Expected: FAILS for 1.0 and 3600.0; passes for 0.0.

- [ ] **Step 3: Replace the timer with a plain flag**

In `GameReader`, replace `_report_gone_at: float | None` with `_report_was_up: bool = False`: set when a frame shows the report, cleared where `_report_gone_at` was cleared (a field clock is read; a scoreboard is aligned). `report_up` returns whether the report shows or `_report_was_up` is set; it no longer reads the time. Delete `REPORT_KEPT` and its comment, and remove it from the import in `tests/unit/scorebug/test_clock.py`. `_report_shows` stays, because the end of a play still needs it.

- [ ] **Step 4: Run the tests that touch the report**

Run: `uv run pytest tests/unit/scorebug/test_clock.py tests/unit/scorebug/test_app.py tests/unit/scorebug/test_watcher.py --no-cov`
Expected: all pass, `test_the_report_is_over_when_the_game_goes_on` included and unchanged.

- [ ] **Step 5: Update the design doc**

In `docs/design/scorebug.md`, step 9, after the sentence "At the top of the game it makes way for the results of each play, known by their buttons." add: "It stays away until the game goes on: the next scoreboard, or the clock back on the field."

- [ ] **Step 6: Commit**

```bash
git add src/athc/scorebug/video/reader.py tests/unit/scorebug/test_clock.py docs/design/scorebug.md
git commit -m "Keep the score away after a play report until the game goes on"
```

---

### Task 4: The play clock counts on while it cannot be read

**Files:**
- Modify: `src/athc/scorebug/video/clock.py` (`_Ticker`; a new method on `RunningClock`)
- Modify: `src/athc/scorebug/video/reader.py` (the `PLAY_CLOCK_KEPT` constant with its comment; the field `_play_clock_at`; the play-clock lines in `_read_field`, in the branch where the field clock was read)
- Modify: `docs/design/scorebug.md` (step 6)
- Test: `tests/unit/scorebug/test_clock.py` (the import of `PLAY_CLOCK_KEPT`; `test_play_clock_shows_zero_and_then_goes`)

**Interfaces:**
- Produces: `RunningClock.play_clock_now(self, now: float) -> int | None`: the play clock counted on from when its number last changed, one second per `pace`, never below 0; `None` if no play clock was read since the clock came back on the field, or the pace is not known.
- Produces: `_Ticker` remembers when the number it was shown last changed (first sight counts as a change), and offers `counted_on(self, now: float, pace: float) -> int | None` for the method above.

- [ ] **Step 1: Replace `test_play_clock_shows_zero_and_then_goes` with the fixture and tests below**

```python
@pytest.fixture
def play_clock(monkeypatch):
    """What the play clock on the field shows; None while it cannot be read."""
    shown: list[int | None] = [None]
    monkeypatch.setattr(reader, "read_play_clock", lambda *_: shown[0])
    return shown


def test_play_clock_counts_on_while_it_cannot_be_read(field, play_clock):
    play_clock[0] = 20
    field.watch(436, FRAME)
    assert field.game.display.play_clock == 20
    play_clock[0] = None
    # The pace is half a second.
    field.watch(436, 0.5 - FRAME)
    assert field.game.display.play_clock == 20
    field.watch(436, FRAME)
    assert field.game.display.play_clock == 19
    field.watch(436, 1)
    assert field.game.display.play_clock == 17
    # A read takes over again.
    play_clock[0] = 18
    field.watch(436, FRAME)
    assert field.game.display.play_clock == 18


def test_play_clock_stops_at_zero(field, play_clock):
    play_clock[0] = 1
    field.watch(436, FRAME)
    play_clock[0] = None
    field.watch(436, 5)
    assert field.game.display.play_clock == 0


def test_play_clock_is_blank_until_it_was_read(field, play_clock):
    field.watch(436, FRAME)
    assert field.game.display.play_clock is None


def test_play_clock_of_the_last_play_does_not_count(field, play_clock):
    play_clock[0] = 20
    field.watch(436, FRAME)
    play_clock[0] = None
    field.watch(None, 1)
    field.watch(430, FRAME)
    assert field.game.display.play_clock is None


def test_play_clock_is_blank_while_the_pace_is_unknown(monkeypatch, frame, play_clock):
    field = Field(monkeypatch, frame)
    field.call_play()
    play_clock[0] = 20
    field.watch(436, FRAME)
    assert field.game.display.play_clock == 20
    play_clock[0] = None
    field.watch(436, FRAME)
    assert field.game.display.play_clock is None
```

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/unit/scorebug/test_clock.py -k "play_clock" --no-cov`
Expected: `test_play_clock_counts_on_while_it_cannot_be_read`, `test_play_clock_stops_at_zero` and `test_play_clock_is_blank_while_the_pace_is_unknown` FAIL (the old number is kept as it is for 1.5 seconds).

- [ ] **Step 3: Add the counting to `clock.py`**

Give `_Ticker` the time its number last changed and `counted_on`, and give `RunningClock` `play_clock_now`, as the Interfaces block says. The tickers are already made new when the clock comes back on the field, which is what makes an old play clock not count.

- [ ] **Step 4: Use it in `reader.py`**

In `_read_field`, where the field clock was read and the play clock was not, set `self.play_clock` to `self.clock.play_clock_now(now)`. Delete `PLAY_CLOCK_KEPT` with its comment and the field `_play_clock_at`, and remove `PLAY_CLOCK_KEPT` from the import in `tests/unit/scorebug/test_clock.py`.

- [ ] **Step 5: Run the file**

Run: `uv run pytest tests/unit/scorebug/test_clock.py --no-cov`
Expected: all pass.

- [ ] **Step 6: Update the design doc**

In `docs/design/scorebug.md`, step 6, after the sentence that ends "and the play clock from the field." add: "A play clock that cannot be read for a moment is counted on from when it last changed."

- [ ] **Step 7: Commit**

```bash
git add src/athc/scorebug/video/clock.py src/athc/scorebug/video/reader.py tests/unit/scorebug/test_clock.py docs/design/scorebug.md
git commit -m "Count the play clock on while it cannot be read"
```

---

### Task 5: The whole change

**Files:**
- Read: `docs/design/scorebug.md`, `README.md`, `docs/usage/scorebug.txt`

- [ ] **Step 1: Read the three docs end to end** and change whatever else the four tasks made untrue. If nothing is, change nothing.

- [ ] **Step 2: Check that the removed names are gone**

Run: `git grep -n -e LONGEST_PLAY -e OVERDUE -e REPORT_KEPT -e PLAY_CLOCK_KEPT -e _report_gone_at -e _play_clock_at -- src tests`
Expected: no output.

- [ ] **Step 3: Run the four checks, one command per call**

Run: `uv run pytest` then `uv run ruff check .` then `uv run ruff format .` then `uv run pyright`
Expected: all green, coverage at or above the floor, and `ruff format` leaves every file unchanged.

- [ ] **Step 4: Check the line endings of every changed file**

Run: `git diff --stat main` to list them, and confirm each is CRLF with a final newline; fix any that is not.

- [ ] **Step 5: Commit whatever Steps 1 to 4 changed**

```bash
git add -A
git commit -m "Tidy up after the clock cleanup"
```

Skip the commit if nothing changed.
