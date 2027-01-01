# Scorebug: FLAG and the New Down from the Picture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The score bug shows FLAG while a penalty is up, and the new down as soon as the results of a play are up.

**Architecture:** `screens.py` tells a penalty by the words "please choose:" below the referee. A new module, `play_results.py`, lines the results' text up by the two buttons below it, reads it with the letters trained in athc-experiments, and finds the down in it. `GameReader` turns both into what shows; the scoreboard always has the last word.

**Tech Stack:** Python 3.13, numpy, OpenCV. No new package.

**Spec:** `docs/superpowers/specs/2026-12-31-scorebug-penalty-and-new-down-design.md`

## Global Constraints

- athc-experiments (`C:\Users\Brian\Projects\PNFL\athc-experiments`) is only read, never changed.
- No pickle files in athc: the letters come as `.npz`, loaded with `allow_pickle=False`.
- The reading is template matching. The code and the documents never call it OCR.
- FLAG and the new down go through `Display.flag`, `Display.down` and `Display.to_go`. The bars are not changed.
- Yards to go are 1 to 99; goal to go is `display.GOAL`.
- Text files are UTF-8 with CRLF. Edits go through the Edit tool.
- Run only the tests of the code just changed. Lint, format and pyright run once, at the very end.
- An expected result of an existing test is never changed to make it pass. If one fails for a reason this plan does not name, stop and report.
- Commit on this branch only. One line of about 60 characters, no mention of any AI tool.

## Review Focus

1. **The first frame of a scoreboard, with the yards not clear yet.** The new down from the results stays, and does not go blank for a frame. Task 4.
2. **The mouse pointer on the text or on a button,** as in most recordings. The down is still right, or not told at all. Task 2.
3. **Results that the browser shows for one frame, or cut off.** The old down or FLAG stays, and the scoreboard tells. Task 4.
4. **A skip in the video from a penalty into another play.** FLAG goes at the next snap, kick, results or scoreboard. Tasks 1 and 4.
5. **The player's own controls over the results.** The down is right or not told, never wrong. Task 2.

---

### Task 1: FLAG while a penalty is up

**Files:**
- Create: `src/athc/scorebug/images/please_choose.png`, rows 324 to 336 and columns 291 to 399 of the test frame `penalty_choice`, in gray
- Modify: `src/athc/scorebug/video/screens.py`, `src/athc/scorebug/video/reader.py`
- Test: `tests/unit/scorebug/test_screens.py`, new `tests/unit/scorebug/test_penalty.py`

**Interfaces:**
- Produces: `screens.is_penalty_up(frame: Image, picture: Picture) -> bool`, the words alone, only asked while the referee is up; `GameReader.flag: bool`, shown as `Display.flag`

- [ ] **Step 1: Write the failing tests for the words.** In `test_screens.py`, at scales 0.7, 1, 1.5 and 2.25 and in the bad stream: `penalty_choice` and `referee` have a penalty (the frame `referee` shows one too). `referee_arm_up`, `referee_turf`, `referee_rain`, `referee_snow` and `referee_on_black` have none. For every frame in the folder, `is_referee_up(...) and is_penalty_up(...)` is True for those two alone. The limit is tested as for `MIN_INJURY_MATCH`: at it, and 0.01 below.
- [ ] **Step 2: Run them.** `uv run pytest --no-cov tests/unit/scorebug/test_screens.py -k penalty`. Expected: FAIL, no `is_penalty_up`.
- [ ] **Step 3: Implement `is_penalty_up`** with `PENALTY_WORDS_AREA = 190, 318, 270, 25` in game coordinates and `MIN_PENALTY_MATCH = 0.63`. Measured at 616 x 480: 0.78 and up with a penalty, 0.48 at most with any other picture of the referee.
- [ ] **Step 4: Run them again.** Expected: PASS.
- [ ] **Step 5: Write the failing tests for what shows**, in `test_penalty.py`, with a game shown frame by frame as `Showing` in `test_snap.py` does it:

```python
def test_flag_shows_while_the_penalty_is_up(showing):
    showing.show("penalty_choice")
    assert showing.game.display.down_text == "FLAG"

def test_another_referee_is_no_penalty(showing):
    showing.show("referee_arm_up")
    assert not showing.game.display.flag

def test_flag_stays_until_the_scoreboard(showing):
    showing.show("penalty_choice", "gameplay", "blank")
    assert showing.game.display.flag
    showing.show("timeouts_3_1")
    assert not showing.game.display.flag
```

  And one test each: FLAG goes at the snap, at a kick, at `halftime`, at `end_of_game_on_black` followed by the results screen, and at a read coin toss. It is back if the clock returns to the same field, as that was no snap. A scoreboard that did not render does not end it.
- [ ] **Step 6: Run them.** `uv run pytest --no-cov tests/unit/scorebug/test_penalty.py`. Expected: FAIL.
- [ ] **Step 7: Implement in `GameReader`.** `_read_field` sets `flag` when the referee and the words are up. It is cleared where a readable scoreboard updates the situation, at a snap or kick, at a break screen and in `_see_toss`. `_Snap` keeps the flag as it was, and `_take_snap_back` restores it. `display` passes it on.
- [ ] **Step 8: Run the tests of the reader.** `uv run pytest --no-cov tests/unit/scorebug/test_penalty.py tests/unit/scorebug/test_screens.py tests/unit/scorebug/test_reader.py tests/unit/scorebug/test_field.py tests/unit/scorebug/test_snap.py`. Expected: PASS. Where a test uses the frame `referee` for any end of a play and now sees FLAG, it takes `referee_arm_up` instead; what it expects stays.
- [ ] **Step 9: Commit.** `git commit -m "scorebug: FLAG while a penalty is up, read from the picture"`

### Task 2: Read the down from the results of a play

**Files:**
- Create: `src/athc/scorebug/video/play_results.py`, `src/athc/scorebug/data/results-letters.npz`, `src/athc/scorebug/images/results_line_up.png`, `src/athc/scorebug/images/pointer.png`
- Modify: `src/athc/scorebug/picture.py`
- Test: new `tests/unit/scorebug/test_play_results.py`, new frames in `tests/unit/scorebug/data/frames`, its `README.md`

**Interfaces:**
- Produces, in `picture.py`: `Picture.cut_color(self, frame: Image, x: int, y: int, width: int, height: int) -> Image`, as `cut` but in blue, green and red, always with `INTER_LINEAR`, which the letters were trained with
- Produces, in `play_results.py`:

```python
@dataclass(frozen=True)
class NewDown:
    down: int
    to_go: int  # GOAL for goal to go
    city: str = ""  # the team in "First down, Denver!", empty without one

def line_up(frame: Image, picture: Picture) -> tuple[Picture, int] | None: ...
def find_down(text: str) -> NewDown | None: ...

class ResultsReader:
    def read(self, frame: Image, picture: Picture) -> NewDown | None: ...
```

- [ ] **Step 1: Bring the data over** with a throwaway script.
  - `results-letters.npz`: the three sets of templates in `templates.pkl` (480, 720 and 1080 lines), `order.npy`, the widths in `shapes.pkl`, and the letters of the font `small` in `fonts.pkl`.
  - `results_line_up.png` and `pointer.png`: `buttons.png` and `pointer.png`, unchanged.
- [ ] **Step 2: Add the test frames,** cut from the saved copies named in `docs/design/game-videos.md`, and describe them in the frames' README:

| Frame | Game, time | Says |
| :--- | :--- | :--- |
| `results_interception` | 48W1, 1:19 | 1st & 10, Denver |
| `results_punt` | 48W1, 3:54 | 1st & 10, Denver |
| `results_kickoff` | 48W1, 11:25 | 1st & 10, Denver |
| `results_called_back` | 48W1, 17:29 | 4th & 20 |
| `results_goal` | 48W4, 29:43 | 1st & goal, New York |
| `results_after_penalty` | 48W4, 22:47 | 1st & 10, Jacksonville |
| `results_touchdown` | 48W1, 4:51 | no down |
| `results_field_goal` | 48W1, 11:09 | no down |
| `results_1080` | 48W15, any with "just over", kept at its size | what its log says |

  `play_report` (2nd & 3, "less than") and `play_report_13_lines` (1st & 10, Jacksonville) are there already.
- [ ] **Step 3: Write the failing tests for `find_down`:**

```python
@pytest.mark.parametrize(("text", "expected"), [
    ("First down, Denver! First and 10 to go. That was A (1)", NewDown(1, 10, "Denver")),
    ("First down, Jacksonville, on the penalty. First and 10 to go.", NewDown(1, 10, "Jacksonville")),
    ("Second and 7 to go.", NewDown(2, 7)),
    ("Second and less than 7 to go.", NewDown(2, 7)),
    ("Third and just over 16 to go.", NewDown(3, 16)),
    ("Fourth and goal.", NewDown(4, GOAL)),
    # As really read: one wrong letter, and 1 and 0 for letters that look the same.
    ("First end 10 to go.", NewDown(1, 10)),
    ("Third end 1ess than 1 t0 g0.", NewDown(3, 1)),
    ("Fvurtlr and goal.", NewDown(4, GOAL)),
    ("Second and 99 to go.", NewDown(2, 99)),
    ("Second and 100 to go.", None),
    ("Second and 0 to go.", None),
    ("Second and 1q to go.", None),
    ("attempts a 31 yard field goal. The kick is good.", None),
    ("Touchdown, Denver! That was A (1)", None),
    ("", None),
])
def test_finds_the_down(text, expected): ...
```

- [ ] **Step 4: Implement `find_down`.** Join all white space to single spaces. Compare the words at each place with the four wordings in the spec, by the closeness of their letters; `SURE = 0.8` of 1, tested at it and just below. The number has to be digits, after `I` and `l` count as 1 and `O` as 0: it is never guessed. Run `uv run pytest --no-cov tests/unit/scorebug/test_play_results.py`. Expected: PASS.
- [ ] **Step 5: Write the failing tests for reading frames.** Every frame of the table and the two existing ones, at scales 0.75, 1, 1.5 and 2.25, each with the picture's place wrong by nothing and by 1 pixel of the game to each of the four sides. Further:
  - the pointer, drawn over the down in the text: right or None
  - `controls_over_a_report`: right or None
  - `gameplay`, `blank`, `penalty_choice`: None, as `line_up` finds no buttons
  - at scale 0.74 None, at 0.75 read: `MIN_SCALE = 0.75`. At 0.6 about 1 in 5 was wrong.
- [ ] **Step 6: Implement `line_up`.** In the game's own pixels (`picture.in_game_pixels()`):
  - Find the buttons' row with `best_match` in `195, 60, 250, 240`, which has to be 0.72 or more. The row is then the nearest one that is 1 more than a multiple of 12, as the text has 12 rows a line.
  - Move the picture by steps of 0.5 down to 0.04 pixels to each side, for as long as the buttons at `203, row` match better. 2 ms.
  - The text is then `BUTTONS_TO_TEXT = 0.84, 0.28` pixels further right and down. That was measured on 48W1 and 48W4, and 48W15 at 1080p agreed.
  - The text's area is `200, 14, 244, row - 30`.
- [ ] **Step 7: Implement the reading,** ported from `tools/play_text/reader.py`: `ink`, `uncovered`, `rows`, `_letters`, `_drawn_like` and `TemplateOcr` with `_line`, `_costs` and `_best_path`. Left out are the penalty box, the word list and everything in `repair.py` and `league.py`. `ResultsReader` keeps the set of templates that read last, and tries the two others only when that one tells no down. The data is loaded once, at the first read.
- [ ] **Step 8: Run the tests.** `uv run pytest --no-cov tests/unit/scorebug/test_play_results.py`. Expected: PASS.
- [ ] **Step 9: Commit.** `git commit -m "scorebug: read the down from the results of a play"`

### Task 3: Check every size of video

**Files:**
- Modify: `docs/design/game-videos.md`, the spec's section "Measured"

**Interfaces:**
- Consumes: `ResultsReader.read`, `screens.is_penalty_up`, and `locate.py` for where the game is

- [ ] **Step 1: Get the videos.** The user has allowed these downloads from YouTube, and no others. Video only, as mp4, into the session's scratchpad. One at a time, as YouTube blocks many lookups in a row. Delete them when the task is done.

| Size | Video |
| :--- | :--- |
| 516 x 360 | [43W18 Redskins@Cardinals B](https://www.youtube.com/watch?v=NCROGGbbDM4) |
| 604 x 480 | [47W18 Vikings@Cardinals](https://www.youtube.com/watch?v=Jy2S1xiq3Ac) |
| 606 x 480 | [35W14 Raiders@Seahawks](https://www.youtube.com/watch?v=PGhPCiY8ebc) |
| 608 x 480 | [48W2 Redskins@Eagles](https://www.youtube.com/watch?v=5vBmvM3Si7Y) |
| 610 x 480 | [48W7 Broncos@Jaguars](https://www.youtube.com/watch?v=6qItWmiD1Ss) |
| 612 x 480 | [34W2 Rams@Panthers](https://www.youtube.com/watch?v=cT_pHHYRRlI) |
| 614 x 480 | [45W4 Broncos@Patriots](https://www.youtube.com/watch?v=2-8eQH63aqU) |
| 852 x 480 | [43W19 Chiefs@Cardinals](https://www.youtube.com/watch?v=-2bv0rNApGI) |
| 1280 x 720 | [48W12 Cardinals@49ers](https://www.youtube.com/watch?v=UqoF1EkVtFA) |

  616 x 480 and 1920 x 1080 are the saved copies of 48W1, 48W4 and 48W15.
- [ ] **Step 2: Measure** with a throwaway script, on the first 15 minutes of each, in parallel and with one math thread for each process. For each play: the down from the results against the one on the next scoreboard. For each picture of the referee: whether it has a penalty, and how well the words match.
- [ ] **Step 3: Judge.** A size passes if no down that was told is wrong and at least 95 of 100 are told. 516 x 360 is below `MIN_SCALE`, so there it passes if nothing is told. If a size fails, find the cause: its place, its scale or its letters. If the cause needs another design, such as a distance for each size, stop and report.
- [ ] **Step 4: Write it down.** A row for each size in the spec's "Measured", and under "By what shows" in `game-videos.md` a penalty of each size with its time. If a size needed a fix, add a frame of it to Task 2's tests.
- [ ] **Step 5: Commit.** `git commit -m "scorebug: down and penalty checked at every video size"`

### Task 4: Show the new down at the results

**Files:**
- Modify: `src/athc/scorebug/video/situation.py`, `src/athc/scorebug/video/reader.py`
- Test: `tests/unit/scorebug/test_tracker.py`, new `tests/unit/scorebug/test_new_down.py`

**Interfaces:**
- Consumes: `ResultsReader`, `NewDown`, `GameReader.flag`
- Produces: `SituationTracker.see_results(down: int, to_go: int, away_has_ball: bool | None) -> None`, where None leaves the ball where it is

- [ ] **Step 1: Write the failing tests,** in `test_new_down.py`, with the real frames and the teams of their game set as names:
  - The results show the new down on the second frame that says the same, not on the first.
  - From FLAG they go straight to the new down: `down_text` is never the old down in between.
  - `results_interception`, `results_punt` and `results_kickoff` give the ball to the team that they name. `results_called_back` leaves it.
  - After a kickoff `play` is `Play.NORMAL`. The play clock and the game clock are as they were.
  - `results_touchdown` and `results_field_goal` change nothing, and FLAG stays.
  - A first down whose team cannot be told, also because both teams are of one city, changes nothing.
  - Results for one frame only change nothing.
  - The next scoreboard wins over the results, whatever it says. A kick's empty place for the down clears it.
  - A scoreboard whose down is there but not clear (`unread_down_28_14`) keeps the down and the ball of the results, on every frame.
  - `hide_at_snap`: the score bug is back at the results, with the new down.
- [ ] **Step 2: Run them.** `uv run pytest --no-cov tests/unit/scorebug/test_new_down.py`. Expected: FAIL.
- [ ] **Step 3: Implement.** In `GameReader._read_field`, while the report shows and its down is not told yet:
  - Read at most `MOST_READS = 6` times for one report, as a read takes 50 ms and runs on the thread of the pictures. Six is tested, and the seventh that does not come.
  - Two reads in a row that agree are told: `see_results`, `_announced = Play.NORMAL`, `_two_point = False`, `flag = False`.
  - The ball: `city` is compared with the two names that show, by the same closeness as in `find_down`.
  - It starts over with the next report, and a scoreboard ends it.
  - In `_read_strip`, a scoreboard whose down is there (`_has_down`) but not read takes the down and the ball that the results told, if they told any since the last scoreboard.
- [ ] **Step 4: Run the tests of the reader.** `uv run pytest --no-cov tests/unit/scorebug/test_new_down.py tests/unit/scorebug/test_penalty.py tests/unit/scorebug/test_tracker.py tests/unit/scorebug/test_situation.py tests/unit/scorebug/test_reader.py tests/unit/scorebug/test_field.py tests/unit/scorebug/test_snap.py tests/unit/scorebug/test_watcher.py`. Expected: PASS.
- [ ] **Step 5: Commit.** `git commit -m "scorebug: the new down shows with the results of the play"`

### Task 5: Documents, and the last checks

**Files:**
- Modify: `docs/design/scorebug.md`, `docs/usage/scorebug.txt`, `docs/usage/CHANGELOG.txt`, `STATUS.md`, `WORKLOG.md`, `TODO.md`, `tests/unit/scorebug/README.md`

- [ ] **Step 1: `docs/design/scorebug.md`,** read end to end. Change what is no longer so: FLAG that nothing sets, the penalty's buttons, where the down comes from, the layout and its file tables, what a read costs, the limits. Add how a penalty and the results are read.
- [ ] **Step 2: The others.**
  - `TODO.md`: take out "highlight penalties in video processing" and "down and distance from the play results text".
  - `CHANGELOG.txt`: nothing new, as no released version has the scorebug and its line covers this.
  - `STATUS.md`, `WORKLOG.md`: new entries at the top of their section.
  - `docs/usage/scorebug.txt`: FLAG, and when the down changes.
  - The test matrix: the three new test files and the new counts.
- [ ] **Step 3: Commit.** `git commit -m "scorebug: documents for FLAG and the new down"`
- [ ] **Step 4: After the code review and its fixes,** run the affected tests once: `uv run pytest --no-cov tests/unit/scorebug tests/integration/test_scorebug.py`. Then one at a time `uv run ruff check .`, `uv run ruff format .` and `uv run pyright`. Expected: all pass.
- [ ] **Step 5: Commit what they changed,** and report: what was built, the table of Task 3, and every choice this plan did not make.
