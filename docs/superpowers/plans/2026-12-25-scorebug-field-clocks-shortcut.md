# Scorebug Field Clocks Shortcut Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ctrl+Alt+C switches between using and ignoring the game's field clocks, on by default and remembered in the settings file, in place of the constant `USE_FIELD_CLOCKS`.

**Architecture:** `Look` keeps the choice, next to `hide_at_snap`, and saves it. `App` hands it to every `Watcher` on every tick, and `Watcher.take` hands it to its `GameReader` with every frame. The reader uses it where the constant was.

**Tech Stack:** Python 3.13, OpenCV, numpy, tomlkit, pytest, ruff, pyright, uv.

**Spec:** `docs/superpowers/specs/2026-12-25-scorebug-field-clocks-shortcut-design.md`

## Global Constraints

- The name is `use_field_clocks` everywhere: the shortcut in `[shortcuts]`, the choice in `[last_used]`, and the attribute on `Look`, `Watcher` and `GameReader`.
- Exact words. Shortcut list: `Use or ignore the field clocks`. Notices: `Using the field clocks` and `Ignoring the field clocks`.
- The user's default is on: `Look.use_field_clocks = True`. `Watcher` and `GameReader` start with `False`, until the app says otherwise, so the tests of our own clocks stay exactly as they are.
- Never change an expected result, fixture or assertion to make a failing test pass. The code is wrong then: find the cause, and if a test would have to change, stop and report. The only existing tests this plan changes are the ones it names, because the constant they use is gone or a list of keys has a new one.
- Every limit gets a test at the limit and one past it.
- While building, run only the tests of the code just changed, with `--no-cov`. The full checks run once, after the last edit, review fixes included, one command per call: `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`. If one fails, fix the cause and rerun only that one. Never run any of them before the first change.
- Every text file is UTF-8 with CRLF line endings and a final newline.
- Commit messages are one line, no body, and never mention an AI tool. No Co-Authored-By trailer. The same goes for comments and docs.
- Work only in this worktree, on `worktree-scorebug-field-clocks-shortcut`. Never commit to main. Do not merge.
- Comments say why, not what. Docs are very simple and high-level.

## Review Focus

- A settings file from before this version, or one with nonsense in it: the field clocks are used, and the new shortcut is added to the file. (Task 2)
- Ignored, and then used again a second or two later: the stretch in between is not taken for one long tick, so the speed stays right. (Task 1)
- Switched to ignore while the game clock runs before the snap: ours runs on, but not longer than the play clock lasts. (Task 1)
- An exhibition game that is quit with the field clocks used: the next game does not start with the old time. (Task 1)
- Two windows, or a window opened after the key was pressed: all of them get the choice. (Task 2)

---

### Task 1: The reader takes the choice

**Files:**
- Modify: `src/athc/scorebug/video/reader.py`, `src/athc/scorebug/video/clock.py`, `src/athc/scorebug/video/watcher.py`
- Test: `tests/unit/scorebug/test_reader.py`, `tests/unit/scorebug/test_clock.py`, `tests/unit/scorebug/test_watcher.py`

**Interfaces:**
- Produces:
  - `GameReader.use_field_clocks: bool = False`, a public field. `USE_FIELD_CLOCKS` and its comment are gone; what the comment says that still holds moves to the field, shorter.
  - `Watcher.use_field_clocks: bool`, `False` at the start. `take` sets `self.game.use_field_clocks` from it right beside `self.game.clock.measures`, so a new game or one from before gets it too.
  - `RunningClock.forget_field_clocks(self) -> None`: starts `_field_game` and `_field_play` over.

- [ ] **Step 1: Write the failing clock tests** in `tests/unit/scorebug/test_clock.py`, with the others under "The clocks on the field".
  - `test_no_tick_is_timed_across_a_stretch_without_the_field_clocks`: three ticks of 0.5 seconds, `forget_field_clocks()`, then the next second seen 2.0 seconds later. The pace stays 0.5, and that second is not among `clock._ticks`.
  - `test_the_field_play_clock_limits_how_long_the_game_clock_runs_on`, with `seen` and `gone` as parameters: `running(video, play_left=40)`, then `see_field_clocks(590, 3, video.now)`. After 2, 3 and 4 of the game's seconds with no snap, `video.gone` is 2, 3 and 3. The same with a play clock of 0: nothing is gone after 1.
- [ ] **Step 2: Write the failing reader tests** in `tests/unit/scorebug/test_reader.py`.
  - The helper `_watch` sets `game.use_field_clocks` in place of patching the constant. `Watched` takes it as an argument.
  - `test_the_field_clocks_are_not_read`: the line on the constant becomes `assert GameReader().use_field_clocks is False`; the rest stays. The two tests named `test_with_the_constant_on_...` are renamed to `test_when_used_...`; their assertions stay.
  - `test_ignored_from_the_middle_on_ours_go_on_by_themselves`: `two_plays` from its first frame with the field clocks used, ignored from frame 1700 on. From 1700 on neither `read_field_clock` nor `read_play_clock` is called. At 1700 both clocks are what they were at 1699 or one less, up to 1830 both are the field's or one more, never less, and the snap is at 1831.
  - `test_used_from_the_middle_on_ours_follow_at_once`: ignored up to 1699, used from 1700 on. On 1700 and on every later frame with field clocks, both are the field's. The snap is at 1831.
  - `test_switching_back_and_forth_does_not_change_the_pace`: used, but ignored for 10 frames of every 60 between 1239 and 1457. At 1457 there are ticks in `clock._ticks`, and every one of them is `pytest.approx(0.7)`.
  - `test_the_field_clocks_are_not_used_before_a_score_is_known`: a new reader with them used, that reads frames 1239 to 1300 of `two_plays` only. `situation.seconds_left` is still 15:00, and neither read function is called.
- [ ] **Step 3: Write the failing watcher tests** in `tests/unit/scorebug/test_watcher.py`. `Window` and the fixtures `play` and `straight` take `field_clocks=False`; `straight` keeps it in its key. `play` checks frame 1750 as now without them; with them, that both clocks are the ones the field shows there.
  - `test_the_watcher_hands_on_whether_the_field_clocks_are_used`: with `True` and `False`, after `take` on a gameplay window the game has the same. Still so after `new_game()`, and after `new_game(game)` with a game that has the other one, each with another `take`.
  - `test_every_pause_resumes_where_the_field_clocks_stand`: each of `PAUSES` with the field clocks used, from frame 1590, paused at 1750, compared to 1830, against `straight` with them used. The clocks stand still during the pause.
  - `test_a_game_that_was_quit_leaves_no_time_behind`: with the field clocks used, `save_question`, then the field once more at 1750. `display` is None and the game's `situation.seconds_left` is 15:00.
  - `test_switched_during_a_pause_ours_follow_at_the_next_frame`: ignored, paused at 1750 with `game_paused`, then used. With the next frame of the same pause both clocks are the field's, read off that frame, and they stand still.
- [ ] **Step 4: Run them.** `uv run pytest tests/unit/scorebug/test_clock.py tests/unit/scorebug/test_reader.py tests/unit/scorebug/test_watcher.py --no-cov`. Expected: the new ones fail, for the missing names.
- [ ] **Step 5: Implement.**
  - `reader.py`, in `_read_field`, on the field: used and a score is known, `_see_field_clocks`; otherwise `clock.forget_field_clocks()`. A short comment says why a score must be known.
  - `clock.py`, in `see_field_clocks`: a play clock that was read is also the new `_wait`. Correct the docstrings that say "for as long as the field clocks are used at all".
  - `watcher.py`: as under Interfaces.
- [ ] **Step 6: Run them again.** Expected: PASS, with no other test changed.
- [ ] **Step 7: Commit.** `scorebug: use or ignore the field clocks by a setting, not a constant`

### Task 2: The shortcut, the notice and the settings file

**Files:**
- Modify: `src/athc/scorebug/keys.py`, `src/athc/scorebug/look.py`, `src/athc/scorebug/app.py`
- Test: `tests/unit/scorebug/test_look.py`, `tests/unit/scorebug/test_app.py`, `tests/unit/scorebug/test_settings.py`

**Interfaces:**
- Consumes: `Watcher.use_field_clocks` from Task 1.
- Produces:
  - `keys.USE_FIELD_CLOCKS = "use_field_clocks"`, last in `USUAL` as `"Ctrl+Alt+C"` and last in `WHAT_THEY_DO`.
  - `Look.use_field_clocks: bool = True`, after `hide_at_snap` and before `hidden`; saved by `save` after `hide_at_snap`. `load_look` takes everything but a real `false` as `True`.
  - `app.FIELD_CLOCKS: dict[bool, str]`, beside `AT_SNAP`, with the two notices.

- [ ] **Step 1: Write the failing tests.**
  - `test_look.py`: `test_the_field_clocks_are_used_unless_switched_off`: `Look()` uses them. A file whose `[last_used]` has a style and sizes and, by parameter, no `use_field_clocks`, `true`, `false`, `0`, `"no"`, loads as True, True, False, True, True. `test_is_remembered` also saves and loads a look with `use_field_clocks=False`, and one with it back on.
  - `test_app.py`:
    - `test_shortcuts_use_or_ignore_the_field_clocks`: at the start `running.watcher.use_field_clocks` is True. After the key it is False, and so is `load_look(desktop.settings_file).use_field_clocks`; after the key again both are True. `FakeWatcher` starts with `None`.
    - `test_the_choice_comes_back_with_the_next_start`: after the key, a second `App(load_look(desktop.settings_file))` hands False to its watcher.
    - `test_every_window_gets_the_choice`: two windows with a game, and a third that opens after the key: all have False.
    - `test_says_what_changed_over_the_game` also covers the new key: first `Ignoring the field clocks`, then `Using the field clocks`.
    - `test_a_change_that_shows_by_itself_is_not_said` leaves out the new key too.
    - `test_says_nothing_while_the_score_is_switched_off` also covers the new key: nothing is said and the choice stays.
    - `test_tells_what_the_shortcuts_are` also has the exact line `"  Ctrl+Alt+C        Use or ignore the field clocks\n"`.
  - `test_settings.py`: `test_a_file_from_before_the_field_clocks_shortcut_gets_it`: a file with every other shortcut and a `[last_used]`. `load_shortcuts` returns `Ctrl+Alt+C` for it with no problem, the file has the line, and the rest is as it was.
- [ ] **Step 2: Run them.** `uv run pytest tests/unit/scorebug/test_look.py tests/unit/scorebug/test_app.py tests/unit/scorebug/test_settings.py tests/unit/scorebug/test_keys.py --no-cov`. Expected: the new ones fail.
- [ ] **Step 3: Implement.** `App._obey_shortcuts` does for the new key what it does for `HIDE_AT_SNAP`. `App._follow` sets the choice on every watcher in the loop that calls `set_in_front`. The comment on the notices covers both.
- [ ] **Step 4: Run them again.** Expected: PASS.
- [ ] **Step 5: Commit.** `scorebug: Ctrl+Alt+C uses or ignores the field clocks`

### Task 3: Docs

**Files:**
- Modify: `README.md`, `docs/usage/scorebug.txt`, `docs/design/scorebug.md`, `TODO.md`

- [ ] **Step 1: `README.md` and `docs/usage/scorebug.txt`.**
  - The table of keys, after Ctrl+Alt+H: `Ctrl+Alt+C`, `Use or ignore the field clocks, when they show`.
  - The part on what Ctrl+Alt+H says covers Ctrl+Alt+C too, with its two notices. In `README.txt` they stand in the list: the score takes its time from them; the score runs on its own clocks.
  - "Good to know", where it says that the scorebug runs its own clocks: when the field clocks show, they set ours; Ctrl+Alt+C ignores them, to see how close ours come.
  - `README.txt`, "SWITCHING OFF THE FIELD CLOCKS": the same in one sentence, so nobody takes the key for the game's own checkbox.
- [ ] **Step 2: `docs/design/scorebug.md`.** Read it from start to end. The part on `USE_FIELD_CLOCKS` becomes the shortcut: used by default, what they set, what they never tell, and the three rules from the spec. Also the shortcuts and the settings file in 8, the notice in 9, and the limit that says the time between two score screens is counted, not read.
- [ ] **Step 3: `TODO.md`.** The entry on `USE_FIELD_CLOCKS` becomes a finished one at the top of the list: `- [x] Ctrl+Alt+C to use or ignore the field clocks, in place of the constant USE_FIELD_CLOCKS`.
- [ ] **Step 4: Look for leftovers.** Search `src`, `tests`, `README.md`, `TODO.md`, `docs/design` and `docs/usage` for `USE_FIELD_CLOCKS`. Only the name in `keys.py`, its uses and the TODO entry are left.
- [ ] **Step 5: Commit.** `Docs: Ctrl+Alt+C uses or ignores the field clocks`

### Task 4: Review and checks

- [ ] **Step 1: Review.** One fresh reviewer, on Opus at high effort, reads the whole branch against the spec, this plan and `AGENTS.md`. It runs no checks.
- [ ] **Step 2: Fix** every finding you agree with, major and minor alike, tests first, running only the tests of the code just changed.
- [ ] **Step 3: The full checks, once,** as under Global Constraints.
- [ ] **Step 4: Commit** what the review changed, in one line that says what it is.
