# Scorebug Pause Screens Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Both clocks stop on the game's camera, Game Settings, Detail Settings and statistics screens and on the question whether to view the statistics; the four screens also hide the score.

**Architecture:** `pause.py` knows the screens by an image of their words, next to the messages it knows already. `Watcher` adds a screen to what holds the game's time and reads nothing on it. `GameReader.hold` becomes the one function that pauses and resumes; on resume it also tells the snap watcher not to compare across the pause.

**Tech Stack:** Python 3.13, OpenCV, numpy, pytest, ruff, pyright, uv.

**Spec:** `docs/superpowers/specs/2026-12-25-scorebug-pause-screens-design.md`

## Global Constraints

- Only these five screens. The P message and the question whether to quit stop the clocks and keep showing the score, as now. No other screen, message or pause is added.
- The statistics question stops both clocks and does not hide the score.
- On resume only the clocks that ran before go on.
- The screens count in the game's own window, on Discord and on YouTube alike.
- Never change an expected result, fixture or assertion to make a failing test pass. The code is wrong then: find the cause, and if a test would have to change, stop and report. Adding a case to a list of cases is fine.
- Every limit gets a test at the limit and one just below it.
- While building, run only the tests of the code just changed, with `--no-cov`. The full checks run once, after the last edit, review fixes included, one command per call: `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`. If one fails, fix the cause and rerun only that one. Never run any of them before the first change.
- Every text file is UTF-8 with CRLF line endings and a final newline.
- Commit messages are one line, no body, and never mention an AI tool. No Co-Authored-By trailer. The same goes for comments and docs.
- Work only in this worktree, on `worktree-scorebug-pause-screens`. Never commit to main. Do not merge.
- Comments say why, not what. Docs are very simple and high-level.

## Review Focus

- Halftime has statistics pages too: the score stays away there, and the coin toss on black that follows is still read. (Task 2)
- The settings opened from the camera screen lead back to it over a black frame: the players still count as set. (Task 2)
- A window that is resized or loses its picture on one of the screens does not stay paused for good. (Task 2)
- A game that is quit or replaced while a screen was up starts without a pause. (Task 2)
- An ordinary frame taken for a screen would stop the clocks: no other test frame may be. (Task 1)

---

### Task 1: Know the screens and the question

**Files:**
- Create: `tests/unit/scorebug/data/frames/{camera_screen,game_settings,detail_settings,statistics_question,statistics}.png`
- Create: `src/athc/scorebug/images/{camera_mode,camera_what,sideline_report,statistics,statistics_question}.png`
- Modify: `src/athc/scorebug/video/pause.py`, `tests/unit/scorebug/data/frames/README.md`
- Test: `tests/unit/scorebug/test_pause.py`

**Interfaces:**
- Produces, in `athc.scorebug.video.pause`:
  - `Message.STATISTICS = "statistics_question.png"`, returned by `read_message`.
  - `class GameScreen(Enum)`: `CAMERA`, `SIDELINE_REPORT` (Game Settings and Detail Settings), `STATISTICS`. The camera screen has two images, the buttons "Mode" and "What", and either is enough.
  - `read_screen(frame: Image, picture: Picture) -> GameScreen | None`, and `SCREENS`, with a limit for each image.

The owner's screenshots are there as `tests/unit/scorebug/data/frames/<name>_window.png`, 642 x 507, with a scorebug over the bottom.

- [ ] **Step 1: Make the test frames.** Shrink each `<name>_window.png` to 616 x 480 with `cv2.INTER_AREA`, as `<name>.png`. Describe both sets in `tests/unit/scorebug/data/frames/README.md`, next to `game_paused`.
- [ ] **Step 2: Write the failing tests**, in the way of the tests for the messages beside them.
  - Add `("statistics_question", Message.STATISTICS)` to `MESSAGES`.
  - `SCREENS = [("camera_screen", CAMERA), ("game_settings", SIDELINE_REPORT), ("detail_settings", SIDELINE_REPORT), ("statistics", STATISTICS)]`
  - `test_knows_the_games_own_screens`: every one of `SCREENS` at scale 0.7, 1, 1.5 and 2.25 through `in_window`, and with the picture's size 1 % off either way.
  - `test_knows_the_screens_in_a_bad_stream`: through `in_bad_stream`, `Picture(0, 0, 1.3)`.
  - `test_knows_the_screens_in_the_games_own_window`: `<name>_window`, at `Picture(0, 0, 642 / 616)` and `Picture(0, 0, 507 / 480)`; the same for the question with `read_message`.
  - `test_no_other_frame_is_one_of_the_screens`: every other 616 x 480 frame in `FRAMES`, and every 30th frame of the clips `two_plays`, `try` and `two_minute_warning`, gives None.
  - `test_how_well_each_screen_must_match`: with `best_match` patched to an image's limit it is that screen, 0.01 below it is none.
  - `test_either_button_tells_the_camera_screen`: known with either button covered, not with both. It is also known with the bottom of the picture cut off or covered.
  - `test_the_mouse_pointer_never_ends_a_screen`: with the game's pointer at every place over and around each image, the screen stays known.
- [ ] **Step 3: Run them.** `uv run pytest tests/unit/scorebug/test_pause.py --no-cov`. Expected: import error for `GameScreen`.
- [ ] **Step 4: Cut the images** from the new 616 x 480 frames, gray, tight around the words: the buttons "Mode" and "What" of the camera screen, SIDELINE REPORT, STATS, and "OK to view game statistics? (Y/N)". Leave out what the scorebug covers.
- [ ] **Step 5: Implement.** Each screen has its place in game coordinates in a dict like `MESSAGES`, and is compared there with `SLACK` around it. Measure every image on all test frames and on the clips of Step 2. Set each limit halfway between the lowest match on its own screens, for the four screens with the mouse pointer at its worst place, and the highest anywhere else, and write both numbers in the comment, as the limits beside it do. If the halves of an image tell it better apart, use `_match_message`. Correct the comment on `MESSAGES` and the module's docstring for the fourth message.
- [ ] **Step 6: Run them again.** Expected: PASS. If the two groups of matches lie less than 0.2 apart, stop and report.
- [ ] **Step 7: Commit.** `scorebug: know the game's camera, settings and statistics screens`

### Task 2: Pause on them, and resume right

**Files:**
- Modify: `src/athc/scorebug/video/watcher.py`, `src/athc/scorebug/video/reader.py`, `src/athc/scorebug/snap.py`
- Test: `tests/unit/scorebug/test_watcher.py`, `tests/unit/scorebug/test_snap.py`, `tests/unit/scorebug/test_reader.py`

**Interfaces:**
- Consumes: `GameScreen`, `read_screen`, `Message.STATISTICS` from Task 1; `is_blank(view)` from `athc.scorebug.video.toss`; `cut_view` from `athc.scorebug.video.screens`.
- Produces:
  - `SnapWatcher.skip_change(self) -> None`: the next view is compared with none. The bursts so far, the time the field showed and a snap that was told all stay.
  - `GameReader.hold(self, is_paused: bool) -> None`: the one function to pause and resume. It holds `game_time`; when that goes on again it calls `_snap.skip_change()`. `Watcher._keep_time` calls it in place of `game_time.hold`.
  - `GameReader.move_camera(self) -> None`: `_snap.skip_change()`, and `_field_before = None`.
  - `Watcher._screen: GameScreen | None`: the screen that is up.

How `Watcher.take` treats a frame, after the main menu and inside the lock:

1. `read_screen` tells the screen. None on an all-black frame (`is_blank`) while `_screen` is set: the screen stays.
2. When `_screen` goes from a screen to None: `move_camera()` after `CAMERA`, `look_away()` after the other two. From one screen to another: nothing.
3. `_look_for_pause` as now; `_keep_time` also holds while `_screen` is set.
4. While `_screen` is set, `take` returns False there: no `game.read`, `on_break` stays as it was.

`in_the_way` is also True while `_screen` is set. `_forget_pause`, `_forget_game`, `new_game` and the main menu clear `_screen` before they keep the time.

- [ ] **Step 1: Write the failing tests for the snap watcher**, in `tests/unit/scorebug/test_snap.py`, with `set_field` and `field` there.
  - `test_a_moved_camera_is_no_snap`: `skip_change()`, then `see(0.0, field(5, 6, 7, 8, 9, 10))` is False.
  - `test_the_snap_right_after_a_moved_camera_is_told`: the same, then `see(1 / 30, ...)` with five more players is True.
  - `test_a_skipped_change_does_not_forget_a_snap`: after a snap and `skip_change()`, five more players are not told again.
- [ ] **Step 2: Write the failing tests for the watcher**, in `tests/unit/scorebug/test_watcher.py`. Give `Window.show` a `screen=""` that puts a whole 616 x 480 frame in place of the clip's, and `Window.messages` the box of `statistics_question`.
  - `test_every_pause_resumes_only_the_clocks_that_ran`, every pause times every state:

    | State | Clip from | Paused at | Compared to |
    | :--- | --: | --: | --: |
    | game clock running before the snap | 1590 | 1750 | 1830 |
    | game clock stopped before the snap | 1230 | 1400 | 1457 |
    | during a play | 1590 | 1840 | 1858 |

    The pauses: the messages `game_paused`, `quit_question` and `statistics_question`, the window not in front (all with `GAME`), the button of a paused video (with a YouTube title), and the four screens (with `GAME`). The game opens neither settings nor statistics during a play, so those have no third state. Each pause lasts 600 seconds, and `clocks` stay the same throughout. After it, `clocks` and `after_snap` equal those of a window that was never paused, on every frame up to the last.
  - `test_the_screens_hide_the_score_and_the_question_does_not`: `in_the_way` is True on each of the four, False on the frame after, and False on the question, with `GAME`, `DISCORD` and a YouTube title.
  - `test_the_snap_is_found_after_the_camera_screen`: paused at 1750, played on: `after_snap` first at 1831.
  - `test_a_camera_that_was_moved_is_no_snap`: paused at 1750, then frame 1750 shown mirrored (`[:, ::-1]`) for a second: no snap, and the game clock still runs.
  - `test_after_settings_the_players_get_set_again`: `game_settings`, `detail_settings` and `statistics` at 1750, then the clip from 1660 on: `after_snap` first at 1831.
  - `test_settings_from_the_camera_screen_lead_back_to_it`: `camera_screen`, `game_settings`, `blank`, `camera_screen`, then 1751 on: `after_snap` first at 1831.
  - `test_a_black_frame_does_not_end_a_screen`: `statistics`, then `blank`: still held and `in_the_way`; then the field: neither.
  - `test_statistics_at_halftime_keep_the_break`: `halftime`, `statistics`, `blank`: `on_break` stays True; then `toss_box_on_black` is read (`game.clock.kick_due`).
  - `test_nothing_leaves_a_screen_behind`: with a screen up, a resized window, `new_game()`, and the main menu each leave `game_time.is_held` and `in_the_way` False.
- [ ] **Step 3: Write the failing test for the reader**, in `tests/unit/scorebug/test_reader.py`: `test_after_a_moved_camera_the_picture_is_no_kick`: as `test_nothing_that_moves_during_a_pause_is_the_kick`, with `hold` and `move_camera()` before the game goes on: `kick_due` stays True.
- [ ] **Step 4: Run them.** `uv run pytest tests/unit/scorebug/test_snap.py tests/unit/scorebug/test_watcher.py tests/unit/scorebug/test_reader.py --no-cov`. Expected: the new ones FAIL, but the pauses there already may pass in `test_every_pause_resumes_only_the_clocks_that_ran`.
- [ ] **Step 5: Implement** as above. `SnapWatcher._shown_at` must not start over in `skip_change`, or the field's first third of a second is skipped again and a snap in it is lost.
- [ ] **Step 6: Run them again.** Expected: PASS, the old ones unchanged.
- [ ] **Step 7: Commit.** `scorebug: pause and hide on the game's camera, settings and statistics screens`

### Task 3: Docs, review and the full checks

**Files:**
- Modify: `docs/design/scorebug.md`, `README.md`, `TODO.md`, docstrings of `pause.py` and `watcher.py`

- [ ] **Step 1: Update the docs.**
  - `docs/design/scorebug.md`, read end to end: what pauses the game (step 6), where the score hides (step 9), what the snap compares after a pause. In the limits, the statistics question is known now; the other player's pause in a network game still is not.
  - `README.md`, "Good to know": the clocks also stop on the five screens, and the score hides on four of them.
  - `TODO.md`: a ticked one-line entry at the top.
- [ ] **Step 2: Commit.** `scorebug: docs for the pause screens`
- [ ] **Step 3: Review.** One fresh reviewer on Opus at high effort checks the whole branch against the spec, this plan and its Review Focus. It runs no checks. Fix every finding you agree with, major and minor.
- [ ] **Step 4: Run the full checks once**, as in Global Constraints. All four green.
- [ ] **Step 5: Commit** what the review and the formatter changed, and report: what was built, the measured matches, the review's findings and what became of each, the results of the four checks.
