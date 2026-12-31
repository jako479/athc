# Scorebug Over The Scoreboard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The scorebug stays up over the scoreboard at a visibility set with Ctrl+Alt+V, without blinking on a quick one, and its play clock works there like the game clock.

**Architecture:** `RunningClock` gets the play clock's new rules and tells whether a score screen is still new. `GameReader` knows a score screen that did not render by its colors. `Watcher.cover` says in one answer what the score would lie on, and `App` turns that and the saved percent into an opacity for the overlay.

**Tech Stack:** Python 3.13, OpenCV, numpy, Tk, tomlkit, pytest, ruff, pyright, uv.

**Spec:** `docs/superpowers/specs/2026-12-25-scorebug-over-the-scoreboard-design.md`

## Global Constraints

- The name is `scoreboard_visibility` everywhere: the shortcut in `[shortcuts]`, the percent in `[last_used]`, and the attribute on `Look`.
- Exact words. Shortcut list: `Set visibility over the scoreboard`. Message: `Visibility over the scoreboard: 80%`.
- Ctrl+Alt+V, 2% for every step, 0 to 100, 100 by default, one percent for all styles.
- A new score screen is one that is up for `INSTANT` (0.35 s) times the video's stretch or less. There is one number for that and one place that compares it.
- Never change an expected result, fixture or assertion to make a failing test pass. The code is wrong then: find the cause. The owner changed some behavior, so the tests named under "Tests that change" get the new values given there. If any other test would have to change, stop and report.
- Every limit gets a test at the limit and one past it.
- While building, run only the tests of the code just changed, with `--no-cov`. The full checks run once, after the last edit, review fixes included, one command per call: `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`. If one fails, fix the cause and rerun only that one. Never run any of them before the first change.
- Every text file is UTF-8 with CRLF line endings and a final newline.
- Commit messages are one line, no body, and never mention an AI tool. No Co-Authored-By trailer. The same goes for comments and docs.
- Work only in this worktree, on `worktree-scorebug-ui-tweaks`. Never commit to main. Do not merge.
- Comments say why, not what. Docs are very simple and high-level.

## Tests that change

The owner changed what these check. Nothing else in them changes.

| Test | Now | New |
| --- | --- | --- |
| `test_clock.py`: `test_there_is_no_play_clock_on_the_score_screen` | `None` | 40; renamed `test_the_play_clock_follows_the_score_screen` |
| `test_clock.py`: `test_the_end_of_a_play_stops_the_clocks_before_the_snap_too` | play clock `None` | 27: 34 from when the field came up, 7 seconds before |
| `test_clock.py`: the three tests that pass `dark_for` other than 0 | seconds the button was dark | replaced in Task 3 by how far the play clock dropped |
| `test_reader.py`: `TWO_PLAYS` 1237, 1594, 1655 | play clock `None` | 40, 40, 24 |
| `test_reader.py`: `TWO_MINUTE_WARNING` 56976, 57077, 57140, 57152 | play clock `None` | 40, 12, 40, 40 |
| `test_reader.py`: `test_display_has_a_play_clock_from_the_score_screen` | `None` while the score screen is up | 39 |
| `test_reader.py`: `test_a_half_drawn_scoreboard_changes_no_clock` | play clock `None` | 33: 34 as it went away, and a second later 33. The game clock's line stays |
| `test_reader.py`: the three tests on `_dark_since` and `leave_scoreboard(now, dark)` | seconds | replaced in Task 4 by the number at the pick |
| `test_watcher.py`: `test_the_score_does_not_flash_before_the_scoreboard` | asks `in_the_way` | asks `cover`, which must not be `Cover.NOTHING` |
| `test_app.py`: `test_a_change_that_shows_by_itself_is_not_said` | leaves out two keys | leaves out the new one too |

The play clocks of the recordings are in `tests/unit/scorebug/data/clips/README.md`, read by eye.

## Review Focus

- A settings file from before this version, or one with nonsense in it, such as `true`, `-1`, `101` or `"80"`: 100%, and the shortcut is added to the file. (Task 1)
- The offense picks before the play clock's number could be read: the first number read after that counts as the one at the pick. (Task 3)
- A score screen that does not render at first and then does: it is one score screen, so its time counts from its first frame. (Task 5)
- The game picture has moved, so the scoreboard is not where it was: the color check must never stop the search for it. (Task 5)
- Another shortcut's message comes up while the visibility is being tried on the field: the scorebug is solid again at once. (Task 6)

---

### Task 1: The percent and its key

**Files:**
- Modify: `src/athc/scorebug/look.py`, `src/athc/scorebug/keys.py`
- Test: `tests/unit/scorebug/test_look.py`, `tests/unit/scorebug/test_keys.py`, `tests/unit/scorebug/test_settings.py`

**Interfaces:**
- Produces: `look.SOLID = 100`, `look.VISIBILITY_STEP = 2`, `Look.scoreboard_visibility: int = SOLID`, `Look.fade() -> None`, `keys.SCOREBOARD_VISIBILITY = "scoreboard_visibility"`.

- [ ] **Step 1: Write the failing tests**

```python
def test_visibility_goes_down_and_turns_around_only_at_the_ends():
    look = Look()
    assert look.scoreboard_visibility == 100
    seen = []
    for _ in range(102):
        look.fade()
        seen.append(look.scoreboard_visibility)
    assert seen[:50] == list(range(98, -1, -2))
    assert seen[50:100] == list(range(2, 101, 2))
    assert seen[100:] == [98, 96]


@pytest.mark.parametrize(
    ("saved", "after"), [(0, 2), (1, 0), (2, 0), (99, 97), (100, 98)]
)
def test_visibility_goes_on_from_what_was_saved(saved, after):
    ...
    # Look(scoreboard_visibility=saved), one fade()


@pytest.mark.parametrize(
    ("saved", "read"),
    [
        (0, 0),
        (100, 100),
        (-1, 100),
        (101, 100),
        ("80", 100),
        (80.0, 100),
        (True, 100),
        (None, 100),
    ],
)
def test_visibility_comes_back_only_if_it_makes_sense(tmp_path, saved, read):
    ...
    # None: the line is not in the file, as in one from before this version


def test_visibility_is_the_same_for_every_style():
    ...
    # fade(), next_style(), reset(): it stays 98
```

In `test_keys.py`: Ctrl+Alt+V is read as a shortcut, and is registered so that holding it down repeats, as for `BIGGER`; `HIDE_AT_SNAP` still does not repeat. In `test_settings.py`: a file without the shortcut gets it added.

- [ ] **Step 2: Run them, see them fail:** `uv run pytest --no-cov tests/unit/scorebug/test_look.py tests/unit/scorebug/test_keys.py tests/unit/scorebug/test_settings.py`
- [ ] **Step 3: Implement.** The direction is a field of `Look` that is not saved. Only a real `int` from 0 to 100 counts; a `bool` does not. The key comes last in `USUAL` and `WHAT_THEY_DO`.
- [ ] **Step 4: Run them, see them pass**
- [ ] **Step 5: Commit** `scorebug: Ctrl+Alt+V and the percent it sets`

### Task 2: Overlays that let the game show through

**Files:**
- Modify: `src/athc/scorebug/windows.py` (`paint`), `src/athc/scorebug/bar_overlay.py`, `src/athc/scorebug/overlay.py`
- Test: `tests/unit/scorebug/test_windows.py`, `tests/unit/scorebug/test_bar_overlay.py`, `tests/unit/scorebug/test_overlay.py`

**Interfaces:**
- Produces: `paint(handle, picture, left, top, opacity: float = 1.0) -> bool`; `Overlay.show(display, window, picture, cut_at=None, opacity: float = 1.0)` and the same for `BarOverlay.show`.

- [ ] **Step 1: Write the failing tests**
  - `paint` hands Windows `0x01FF0000` at 1.0, `0x01000000` at 0.0 and `0x01800000` at 0.5: the third byte is `round(255 * opacity)`.
  - `BarOverlay`: the same display and place at another opacity is painted again, without drawing the bar again; at the same opacity it is not painted again.
  - `Overlay`: `-alpha` of its window is the opacity, it is set only when it changes, and the see-through color stays.
- [ ] **Step 2: Run them, see them fail:** `uv run pytest --no-cov tests/unit/scorebug/test_windows.py tests/unit/scorebug/test_bar_overlay.py tests/unit/scorebug/test_overlay.py`
- [ ] **Step 3: Implement.** Windows blends the whole window, so no picture is drawn again for another opacity.
- [ ] **Step 4: Run them, see them pass**
- [ ] **Step 5: Commit** `scorebug: overlays can be see-through`

### Task 3: The play clock's rules

**Files:**
- Modify: `src/athc/scorebug/video/clock.py`
- Test: `tests/unit/scorebug/test_clock.py`

**Interfaces:**
- Produces, on `RunningClock`:
  - `play_clock(now) -> int | None`, as in the table below.
  - `pick_play() -> None`: the offense has picked, at the play clock's number of now. `unpick_play() -> None`: its button is lit again.
  - `leave_scoreboard(now) -> None`, without `dark_for`.
  - `is_new_scoreboard(now) -> bool`: up for `INSTANT * stretch` or less. `leave_scoreboard` uses it too.
  - `game_ends_first(game_left: int, now) -> bool`: the game clock runs and has the same time left as the play clock, or less.
  - `see_field(..., on_field: bool = True)`: whether the frame is the field, and not black, the referee or another screen.
- `MISSED_AFTER = 0.35`, in seconds at the game's own speed.

| State | `play_clock(now)` |
| --- | --- |
| Nothing seen yet; a kick or a try is due; during a play | `None` |
| The end of a play, as `see_field(is_over=True)` tells | 40, standing still |
| A score screen that was read | Its last number; 40 until the first |
| A score screen on which nothing was read yet | What showed before; 40 if a play was under way |
| The field after a score screen that was read | Counts on from there, less what comes off |
| The field after one on which nothing was read | Counts from 34 |
| The field, up without a break for longer than `MISSED_AFTER * stretch` after the end of a play, with no score screen and no field clocks since | Counts from 34, from the field's first frame |

What comes off, when a score screen that was read goes away:

```python
left = min(number, FULL_PLAY_CLOCK)
dropped = picked - left  # `picked` is `number` if the pick was not seen
off = CALL_SECONDS - dropped if 0 <= dropped < CALL_SECONDS else 0
off = min(off, max(left - LOWEST_AFTER_CALL, 0))
```

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize(
    ("picked", "closed", "left"),
    [
        (40, 40, 34),
        (30, 28, 24),  # the spec's table
        (85, 83, 40),
        (43, 41, 37),
        (30, 25, 24),
        (30, 24, 24),  # dropped by 5: one comes off; by 6: none
        (40, 40, 34),
        (41, 41, 35),
        (46, 46, 40),  # 40 and past it
        (30, 31, 31),  # went up: none
        (18, 18, 12),
        (17, 17, 12),
        (12, 12, 12),
        (11, 11, 11),
    ],
)
def test_what_comes_off_goes_by_how_far_the_play_clock_dropped(
    video, picked, closed, left
): ...


def test_a_pick_that_was_not_seen_counts_as_the_last_number(
    video,
): ...  # 28 -> 22, 83 -> 40
def test_a_pick_before_the_first_number_counts_from_that_number(
    video,
): ...  # pick, then 26, 24 -> 20
def test_a_button_that_is_lit_again_was_no_pick(
    video,
): ...  # 30, pick, unpick, 24 -> 18
def test_a_running_game_clock_loses_what_the_play_clock_loses(
    video,
): ...  # 30/28: both lose 4
def test_the_play_clock_follows_the_score_screen(
    video,
): ...  # None read: 40; then 39, 38; unread: 38
def test_the_play_clock_stands_still_at_40_after_a_play(
    video,
): ...  # 60 seconds of is_over
def test_a_moment_of_field_after_a_play_starts_nothing(video):
    ...
    # is_over, field for MISSED_AFTER, is_over, field again: 40 all the time


def test_the_field_after_a_play_starts_the_play_clock_when_no_score_screen_came(video):
    ...
    # 40 at MISSED_AFTER; just past it 34; then it counts from the field's first frame;
    # at half speed the limit is twice as long; a kick due: None; the field clocks set
    # it to 20 in between: it goes on from 20; the game clock stays stopped


def test_a_score_screen_that_was_not_read_starts_the_play_clock_at_34(video):
    ...
    # after the end of a play, and also when no end was seen; a stopped game clock stays stopped


def test_a_kick_or_a_try_has_no_play_clock_after_any_score_screen(video): ...


@pytest.mark.parametrize(("up", "new"), [(INSTANT, True), (INSTANT + 0.01, False)])
def test_a_score_screen_is_new_for_a_moment(
    video, up, new
): ...  # and twice as long at half speed


@pytest.mark.parametrize(
    ("game", "play", "hides"), [(39, 40, True), (40, 40, True), (41, 40, False)]
)
def test_a_running_game_clock_that_ends_first_hides_the_play_clock(
    video, game, play, hides
): ...


def test_with_the_same_number_the_one_that_ticked_first_is_ahead(video):
    ...
    # The play clock ticks a quarter second before the game clock: False on the score
    # screen and on the field after it. The other way around: True on both. Both at
    # once, or no tick seen yet: True.


def test_a_stopped_game_clock_never_hides_the_play_clock(video): ...  # 20 and 40
```

- [ ] **Step 2: Run them, see them fail:** `uv run pytest --no-cov tests/unit/scorebug/test_clock.py`
- [ ] **Step 3: Implement.** On the score screen the game clock runs while it ticked within `STILL_TICKING`; on the field before the snap, `is_running` tells. Both clocks tick at the same rate from the score screen on, so which one is ahead is settled there, and once more by the field clocks when both have ticked. A score screen on which nothing was read changes nothing about the game clock.
- [ ] **Step 4: Change the tests of `test_clock.py` listed above, run them all, see them pass**
- [ ] **Step 5: Commit** `scorebug: the play clock works like the game clock`

### Task 4: The reader hands them over

**Files:**
- Modify: `src/athc/scorebug/video/reader.py`
- Test: `tests/unit/scorebug/test_reader.py`

**Interfaces:**
- Consumes: Task 3.
- Produces: `GameReader.play_clock` hides itself when `clock.game_ends_first(seconds_left, now)`; `GameReader.is_new_scoreboard -> bool`: a score screen is up, and is new.

- [ ] **Step 1: Write the failing tests**
  - `_see_buttons` calls `pick_play` when the offense's button goes dark (`extra_point_6_0`), once, and `unpick_play` when it is lit (`timeouts_3_1`). A new score screen starts with no pick.
  - `is_new_scoreboard`: false on the field; true on the first frame of a score screen; at 0.35 s and just past it.
  - The display has no play clock while the game clock runs with less time than it, and has one while it stands still: `final_28_14`, 0:05 and 39.
  - A pause during a new score screen: it is still new after the pause.
  - `see_field` is told `on_field`: true on `gameplay`; false on `referee`, `play_report`, `blank` and the coin toss.
- [ ] **Step 2: Run them, see them fail:** `uv run pytest --no-cov tests/unit/scorebug/test_reader.py`
- [ ] **Step 3: Implement.** The buttons are looked at after the scoreboard of the same frame was read, as today, so the number at the pick is that frame's.
- [ ] **Step 4: Change the tests of `test_reader.py` listed above, run them all, see them pass.** The recordings must come out right for every other number too.
- [ ] **Step 5: Commit** `scorebug: hide the play clock when the game clock ends first`

### Task 5: A scoreboard that did not render

**Files:**
- Modify: `src/athc/scorebug/video/screens.py`, `src/athc/scorebug/video/reader.py`, `src/athc/scorebug/video/watcher.py`
- Test: `tests/unit/scorebug/test_screens.py`, `tests/unit/scorebug/test_reader.py`, `tests/unit/scorebug/test_watcher.py`

**Interfaces:**
- Consumes: Task 3, `open_scoreboard` and `leave_scoreboard` for a score screen that was not read.
- Produces: `screens.is_unrendered_scoreboard(frame: Image, picture: Picture) -> bool`; `GameReader.scoreboard_rendered -> bool`: whether the last new strip had a scoreboard.

The places, as x, y, width and height in game coordinates, and what counts:

| Place | Where | A pixel counts if |
| --- | --- | --- |
| The strip | 10, 222, 590, 54 | green is 45 or more, and 25 or more above both red and blue |
| The plays above | 28, 108, 562, 94 | red, green and blue are 90 to 170, and within 20 of each other |
| The plays below | 28, 290, 562, 94 | the same |

At least `MIN_COLORED = 0.5` of the pixels must count in each of the three. Leave out the name bars and the upper buttons: they are black for a frame at times.

- [ ] **Step 1: Write the failing tests**
  - `test_screens.py`: true on every score screen in `tests/unit/scorebug/data/frames`, with `half_drawn_7_3`, `half_drawn_15_6` and `garbled_scoreboard`; false on every other picture there, `toss_menu`, `snow_kick_1` and `snow_kick_2` included. The same in a bad stream, with the helper the other tests use for one. Each limit of a pixel and `MIN_COLORED` on made-up pictures: at it and one past it.
  - `test_reader.py`: a score screen on which `align` finds nothing: `play_calling` is true, `scoreboard_rendered` is false, the score, the down and `after_snap` stay, the play clock is 40, and 34 on the field after it. The game clock stays stopped.
  - `test_reader.py`: not rendered on its first frame and rendered on the next: `clock.open_scoreboard` is called once, and it is read. Rendered and then not: it is still the same score screen, and it goes away with the field.
  - `test_watcher.py`: with the picture moved by 12 pixels, a score screen that passes the color check is still handed to the search, and is read once the search has found it.
- [ ] **Step 2: Run them, see them fail:** `uv run pytest --no-cov tests/unit/scorebug/test_screens.py tests/unit/scorebug/test_reader.py tests/unit/scorebug/test_watcher.py`
- [ ] **Step 3: Implement.** `_read_strip` asks for the colors only when `align` gives nothing. `Watcher.take` leaves out the search only for a scoreboard that rendered. The check runs on every frame of the field, so it looks at every fourth pixel or so, not at all of them.
- [ ] **Step 4: Run them, see them pass**
- [ ] **Step 5: Commit** `scorebug: know a scoreboard that did not render by its colors`

### Task 6: Stay up over the scoreboard

**Files:**
- Modify: `src/athc/scorebug/video/watcher.py`, `src/athc/scorebug/app.py`
- Test: `tests/unit/scorebug/test_watcher.py`, `tests/unit/scorebug/test_app.py`

**Interfaces:**
- Consumes: `Look.scoreboard_visibility`, `Look.fade`, `keys.SCOREBOARD_VISIBILITY` (Task 1); `show(..., opacity=)` (Task 2); `GameReader.is_new_scoreboard` (Task 4).
- Produces: `watcher.Cover`, an enum with `NOTHING`, `NEW_SCOREBOARD`, `SCOREBOARD` and `SCREEN`; `Watcher.cover -> Cover`, answered under the lock; `Watcher.in_the_way` is `cover is Cover.SCREEN`.

`SCREEN` is whatever hides the score today but for the score screen: a break, one of the game's own screens, the coin toss. It goes before the other three.

How well the score shows, in percent:

| What | Percent |
| --- | --- |
| `SCREEN`; hiding at the snap and `after_snap`; at the top and `report_up`; no score yet | 0 |
| `NOTHING` | 100 |
| `NEW_SCOREBOARD`, and the score showed right before this score screen | 100 |
| `NEW_SCOREBOARD`, and it was hidden right before | `scoreboard_visibility` |
| `SCOREBOARD` | `scoreboard_visibility` |
| Any of these above 0, while the visibility's own message is up | `scoreboard_visibility` |

- [ ] **Step 1: Write the failing tests**
  - `test_watcher.py`: `cover` on the field, on a new score screen, on one past the limit, at halftime, on the stadium screen, and on each of the game's own screens; from the statistics to a score screen it is never `NOTHING`.
  - `test_app.py`: one test for each row of the table. `FakeWatcher` gets `cover`, worked out from its `in_the_way` and a new `scoreboard` attribute, so the other tests stay as they are. `FakeOverlay.show` takes and keeps `opacity`.
  - A score screen that comes after a play with hiding at the snap on: it shows at the percent on the first tick, and is solid on the field.
  - 0%: the overlay is hidden over the score screen and shows on the field.
  - Ctrl+Alt+V on the field: opacity 0.98 and the message `Visibility over the scoreboard: 98%`; at `NOTICE_FOR` it is solid and the message is gone. Pressed three times in one tick: 94%.
  - Ctrl+Alt+V, then Ctrl+Alt+C: solid at once, with the other message.
  - Ctrl+Alt+V at halftime: only the message.
  - Ctrl+Alt+V after the last style: nothing changes and nothing is said.
  - The percent is in the settings file after every press, and is back at the next start.
- [ ] **Step 2: Run them, see them fail:** `uv run pytest --no-cov tests/unit/scorebug/test_watcher.py tests/unit/scorebug/test_app.py`
- [ ] **Step 3: Implement.** The app remembers the percent of the last tick, without the message's part in it, to know whether the score was hidden right before.
- [ ] **Step 4: Change the two tests listed above, run them all, see them pass**
- [ ] **Step 5: Commit** `scorebug: stay up over the scoreboard`

### Task 7: The docs

**Files:**
- Modify: `docs/design/scorebug.md`, `README.md`, `docs/usage/scorebug.txt`, `TODO.md`

- [ ] **Step 1: `docs/design/scorebug.md`,** read end to end. Section 6: the play clock's rules, what comes off, and the scoreboard that did not render or was missed. Section 8: the new shortcut, the percent in the settings file, and its message. Section 9: it no longer hides on the scoreboard. Limits: take out the one on the time the offense's button was dark, change the one on a play clock that was not read, and add the spec's known limits.
- [ ] **Step 2: `README.md` and `docs/usage/scorebug.txt`,** which is the README that is installed: the shortcut, what it says, and that the score stays up over the scoreboard. Both say today that it hides there. No screenshot changes.
- [ ] **Step 3: The help text:** the list the program prints at its start has the shortcut from Task 1. Check that `athc scorebug --help` says nothing that is no longer true.
- [ ] **Step 4: `TODO.md`:** one ticked line at the top, as the last one has it. Leave the open line on counting on over the scoreboard, and its design in `docs/design/TODO/`: that is not part of this work.
- [ ] **Step 5: Commit** `Docs: the scorebug over the scoreboard`

### Task 8: The full checks and the review

- [ ] **Step 1: A code review of the branch,** by a fresh reviewer on Opus at high effort, who runs no checks. Fix every finding that is right, major and minor.
- [ ] **Step 2: The full checks,** once, one command per call.
- [ ] **Step 3: Commit what is left. Report back. Do not merge.**
