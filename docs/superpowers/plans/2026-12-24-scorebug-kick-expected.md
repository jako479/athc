# Scorebug Kick-Expected Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show the scorebug from the coin toss on, the opening kickoff included, and find the kickoffs that come with no readable score screen.

**Architecture:** A new module, `src/athc/scorebug/video/toss.py`, knows the stadium screen and the coin toss. `GameReader` reads them like it reads a score screen: the stadium screen names the teams, the coin toss sets quarter, clock, timeouts, ball and the kick-expected flag. That flag is the existing `_kick_due` of `RunningClock`, widened: a try's score screen sets it too, and the kick is watched for on field frames only, without waiting for the field clock. `locate.py` also finds the game picture on the stadium screen, so all of this works before the first scoreboard.

**Tech Stack:** Python 3.13, OpenCV, numpy, Windows' text reader (`athc.scorebug.video.names.read_text`), pytest, ruff, pyright, uv.

**Spec:** `docs/superpowers/specs/2026-12-24-scorebug-kick-expected-design.md`

**As built:** Tasks 1 to 5 as written. Tasks 6, 7 and 9 in a smaller form, and Tasks 8 and 10 not at all, at the owner's word; the spec's "As built" lists the differences.

## Global Constraints

- The kick limit stays 5 % (`KICK_SHARE`). No new use of the game clock or the play clock on the field.
- A trustworthy score screen is one whose `scoreboard.read_score` is not None. Nothing else sets or clears the flag from a score screen.
- Every limit that is measured is written beside its constant with the numbers it was measured from, as the other limits in `screens.py` and `situation.py` are.
- Tests first, on real frames. Every limit or range gets a test at the limit and one past it; a range gets min, min-1, max, max+1.
- Never change an expected result, fixture or assertion to make a failing test pass, except the two tests this plan replaces by name in Task 1. Any other failing test means the code is wrong: find the cause, and if it cannot be fixed without changing what a test expects, stop and report.
- The four checks, from the worktree's root, one command per call, never chained: `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`. All four green before the work is called done. Never run any of them before the first change. A single test is run with `--no-cov`.
- Every text file is UTF-8 with CRLF line endings and a final newline.
- Commit messages are one line, no body, and never mention an AI tool. No Co-Authored-By trailer.
- Work only on the branch `worktree-scorebug-kick-expected`, in the worktree `<worktree scorebug-kick-expected>`. Never commit to main. Do not merge.
- Comments say why, not what. Docs are very simple and high-level.
- Videos, cut frames that are not test material, and scripts that only measure go in the session's scratchpad, never in the project. Python that reads a video runs with `-I`.

## The videos

- `<scratchpad 099351270168>\kick-games-2\48W2 Redskins @ Eagles.mp4` (608 x 480, 30 fps) and `48W7 Broncos @ Jaguars.mp4` (610 x 480) in the same folder. Four more games are in that folder and in `...\scratchpad\kick-games\`.
- The snow game: `<recordings>\48W15 Broncos @ Steelers.mp4`.
- If a file is gone: `uvx --from "yt-dlp[default]" yt-dlp --js-runtimes node -f <format> -o <file> <url>`, into a new folder of the scratchpad. 48W2 is https://www.youtube.com/watch?v=5vBmvM3Si7Y and 48W7 is https://www.youtube.com/watch?v=6qItWmiD1Ss .
- Throwaway helpers from the design work, to copy if useful: `sheet.py` (frames tiled into one picture), `scan_dark.py` and `ocr_test.py` in `<scratchpad 292311894484>\`, and `measure_kicks.py` and `watch_opening.py` in `<scratchpad 099351270168>\`.
- **Cutting a test frame.** A video is not exactly the game picture. Find the picture once per video with `find_picture` on one of its scoreboard frames, then warp each wanted frame to 616 x 480 in color with that `Picture`, the inverse of what `in_window` in `tests/unit/scorebug/conftest.py` does. Save as PNG in `tests/unit/scorebug/data/frames/`, look at each one, and add a line to `tests/unit/scorebug/data/frames/README.md` saying what it is and where it is from.

Times below are seconds into the video; the frame number is the time times 30, rounded.

| Frame name | Video | Time | What it is |
| :--- | :--- | ---: | :--- |
| `stadium` | 48W2 | 16.00 | Stadium screen before the game: Washington Redskins at Philadelphia Eagles |
| `stadium_halftime` | 48W2 | 1281.00 | The same screen after halftime |
| `stadium_3com` | 48W12 Cardinals @ 49ers | about 19 | Another stadium, and a city of two words |
| `toss_heads_tails` | 48W2 | 21.00 | Coin toss: the referee and the heads-or-tails box |
| `toss_menu` | 48W2 | about 24 | Coin toss: Receive, Kick, Defend North goal, Defend South goal |
| `toss_box_opening` | 48W2 | 26.50 | "WASHINGTON: Philadelphia chooses to receive. Choose goal to defend." |
| `toss_coin` | 48W2 | 28.50 | The coin alone, after the box |
| `toss_box_halftime` | 48W2 | 1287.50 | "PHILADELPHIA: Washington chooses to receive. ..." with no coin |
| `toss_box_overtime` | 48W2 | 2676.50 | "WASHINGTON: Philadelphia chooses to receive. ..." |
| `garbled_scoreboard` | 48W2 | 2677.87 | A score screen drawn wrong, right after the coin |
| `blank` | 48W7 | 219.27 | An all-black frame between a report and the field |
| `opening_kick_1`, `opening_kick_2` | 48W2 | 30.10, 30.13 | The opening kickoff: last frame before the kick, and the kick. No clock on the field |
| `overtime_field` | 48W2 | 2678.00 | First field frame of the overtime kickoff |
| `try_report` | 48W7 | 219.23 | The report of an extra point |
| `after_try_field` | 48W7 | 219.33 | The field for the kickoff that follows, with no score screen before it |
| `after_try_kick_1`, `after_try_kick_2` | 48W7 | 221.33, 221.37 | That kickoff: last frame before the kick, and the kick |

Check each time by eye before cutting; move a frame or two if the table is off.

## Review Focus

- A video paused on the sentence box, or wound back and forth over the coin toss before any score screen: the quarter goes up once. Tests in Task 6.
- A game that is watched again from the start, or a second game in the same window: it opens at 0 to 0 in the 1st quarter, not with the old score. Test in Task 6.
- The stadium screen at halftime: the score stays, the quarter stays, nothing but the teams is set. Test in Task 6.
- A coin toss read while the teams' cities are not known: no team has the ball, everything else is set. Tests in Tasks 4 and 6.
- A try with the flag set: the try's own camera movement, the referee and the report coming and going are no kick, and nothing is counted. Tests in Tasks 1 and 2.
- One all-black frame in the middle of a game: the scorebug does not hide for it, and with a kick expected the change from black to the field is no kick. Tests in Tasks 2 and 7.

---

### Task 1: The widened flag in the clock

**Files:**
- Modify: `src/athc/scorebug/video/clock.py` (`RunningClock`)
- Test: `tests/unit/scorebug/test_clock.py`

**Interfaces:**
- Produces, on `RunningClock`:
  - `expect_kick(self) -> None`: the coin toss; the same as `see_scoreboard(Play.KICKOFF)`.
  - `play` (property, `Play`): the play that is due. `Play.KICKOFF` once a try is over.
  - `watches_for_kick` (property, `bool`): a kick is expected and the play that is due is a kickoff.
  - `kick_due` (property, unchanged name): a kick is expected. True after the score screen of a kickoff, an extra point or a two-point play, and after `expect_kick`.
  - `miss(...)`: signature unchanged.

**What changes in `RunningClock`:**
- `see_scoreboard(play)` sets `_kick_due` for every play but `Play.NORMAL`.
- `_waits_for_kick` goes. `miss(kicked=True)` starts the count whenever `watches_for_kick` is true, whether or not the field clock was seen. The frame in which the field clock leaves is handled as today and is never the kick.
- `miss(is_over=True)` still stops the count. It no longer clears `_kick_due`. If the play that is due is `Play.EXTRA_POINT`, it becomes `Play.KICKOFF`.
- After the kick `_kick_due` is False, so the next play counts as an ordinary one, as today.

- [ ] **Step 1: Replace two tests, add the new ones**

Remove `test_what_changes_before_the_clock_was_on_the_field_is_no_kick` and `test_what_changes_after_the_play_is_no_kick`. What they pinned moves to the reader in Task 2: the change from a score screen to the field, and whatever shows with the referee or a report, never reaches the clock as a kick. Add:

```python
def test_a_kick_counts_though_no_clock_was_on_the_field(video):
    video.tick(4, 0.5)
    video.clock.see_scoreboard(Play.KICKOFF)
    kick(video)
    assert video.play(0.5 - FRAME) == 0
    assert video.play(FRAME) == 1


def test_the_coin_toss_expects_a_kick(video):
    video.tick(4, 0.5)
    video.clock.expect_kick()
    assert video.clock.kick_due
    assert video.clock.watches_for_kick
    assert video.clock.play is Play.KICKOFF
    kick(video)
    assert not video.clock.kick_due
    assert video.play(1) == 2


@pytest.mark.parametrize(
    ("play", "due"),
    [(Play.KICKOFF, True), (Play.EXTRA_POINT, True), (Play.NORMAL, False)],
)
def test_a_score_screen_sets_or_clears_the_flag(video, play, due):
    video.clock.expect_kick()
    video.clock.see_scoreboard(play)
    assert video.clock.kick_due is due


def test_a_try_comes_before_its_kickoff(video):
    video.tick(4, 0.5)
    video.clock.see_scoreboard(Play.EXTRA_POINT)
    assert not video.clock.watches_for_kick
    # The camera moves on the try itself.
    kick(video)
    assert video.clock.kick_due
    assert video.play(2) == 0


def test_a_kickoff_after_a_try_needs_no_score_screen(video):
    video.tick(4, 0.5)
    video.clock.see_scoreboard(Play.EXTRA_POINT)
    video.play(1)
    # The referee and the report can each be up for many frames.
    video.play(1, is_over=True)
    video.play(FRAME)
    video.play(1, is_over=True)
    assert video.clock.play is Play.KICKOFF
    assert video.clock.watches_for_kick
    kick(video)
    assert not video.clock.kick_due
    assert video.play(0.5 - FRAME) == 0
    assert video.play(FRAME) == 1


def test_the_end_of_a_play_stops_the_count_but_not_the_flag(kickoff):
    kickoff.play(FRAME, is_over=True)
    assert kickoff.clock.kick_due
```

- [ ] **Step 2: Run them and see them fail**

Run: `uv run pytest tests/unit/scorebug/test_clock.py -k "kick or flag or try or coin_toss" --no-cov`
Expected: the new tests fail (`expect_kick`, `play`, `watches_for_kick` do not exist); the other kickoff tests pass.

- [ ] **Step 3: Change `RunningClock` as listed above**

- [ ] **Step 4: Run the whole file**

Run: `uv run pytest tests/unit/scorebug/test_clock.py --no-cov`
Expected: all pass. `test_a_kick_means_nothing_on_another_play`, `test_only_the_first_kick_starts_the_count`, `test_the_play_after_a_kickoff_is_an_ordinary_one` and every `test_display_*` kickoff test pass unchanged.

- [ ] **Step 5: Commit**

`git commit -m "scorebug: one kick-expected flag, also set by a try"`

---

### Task 2: Dark frames, and watching for the kick on the field only

**Files:**
- Create: `src/athc/scorebug/video/toss.py`, `tests/unit/scorebug/test_toss.py`
- Modify: `src/athc/scorebug/video/reader.py` (`_read_field`, `_is_kick`)
- Test: `tests/unit/scorebug/test_toss.py`, `tests/unit/scorebug/test_clock.py`
- Frames: `blank`, `toss_coin`, `toss_heads_tails`, `toss_menu`, `toss_box_opening`, `toss_box_halftime`, `garbled_scoreboard`, `opening_kick_1`, `opening_kick_2`, `try_report`, `after_try_field`, `after_try_kick_1`, `after_try_kick_2`, `overtime_field`

**Interfaces:**
- Produces, in `toss.py`:
  - `is_dark(view: Image) -> bool`: most of the view is black. `view` is what `screens.cut_view` returns.
  - `is_blank(view: Image) -> bool`: all of it is black.
- Consumes: `RunningClock.watches_for_kick` (Task 1).

**Measure first, before any code.**
- With the present code, on every kickoff of the seven games: the most that changes between two field frames in a row (`is_kick`'s measure), from the first field frame after the score screen, the coin toss or the black frames up to the kick, the frames with the field clock included. It must stay below 5 % everywhere before the kick. If it does not, stop and report the kickoff, the time and the share; do not pick another rule.
- Over every frame of 48W2 and 48W7, the share of `cut_view` pixels darker than a fixed gray: on blank frames, on every kind of coin-toss frame, and the highest on any other frame. Pick the gray, `DARK_SHARE` and `BLANK_SHARE` in the gaps, and write the numbers beside the constants.

**The reader's rule.** In `GameReader._read_field` a frame is the field unless one of these holds: `is_dark` of its view; the referee, a report or a break screen is up (`is_over`); it is mostly gray, `locate.may_be_play_calling(frame, picture)`, which is what a score screen drawn wrong looks like. While `clock.watches_for_kick`, a frame that is not the field is skipped and `_field_before` is forgotten; a score screen forgets it too. The kick is `is_kick(before, view)` between two field frames in a row. A frame that shows the field clock is a field frame but never the kick, as today. `is_over` has to be known before the kick is decided, so the order inside `_read_field` changes; what it does otherwise stays. When the kick is seen, `after_snap` becomes True.

- [ ] **Step 1: Cut the frames listed above and write the failing tests**

In `tests/unit/scorebug/test_toss.py`:

```python
@pytest.mark.parametrize(
    ("name", "dark", "blank"),
    [
        ("blank", True, True),
        ("toss_coin", True, False),
        ("toss_heads_tails", True, False),
        ("toss_menu", True, False),
        ("toss_box_opening", True, False),
        ("toss_box_halftime", True, False),
        ("gameplay", False, False),
        ("opening_kick_1", False, False),
        ("garbled_scoreboard", False, False),
        ("halftime", False, False),
        ("timeouts_3_1", False, False),
    ],
)
def test_knows_a_dark_and_a_blank_frame(frame, name, dark, blank):
    view = cut_view(frame(name), WHOLE)
    assert is_dark(view) is dark
    assert is_blank(view) is blank
```

Plus one test each at `DARK_SHARE` and `BLANK_SHARE` and just below, on views made by blacking out a measured share of `gameplay`.

In `tests/unit/scorebug/test_clock.py`, with the `Field` helper (its `field` fixture has the pace at half a second):

```python
def expect_a_kick_after_a_try(field, frame) -> None:
    """Show a try's score screen, the try, and its report."""
    field.scoreboard = frame("try_kicks_13_6")
    field.call_play()
    field.field = frame("gameplay")
    field.watch(420, 0.5)
    field.watch(None, 1)
    field.field = frame("try_report")
    field.watch(None, 1)


def test_a_kickoff_after_a_try_is_found_with_no_score_screen(field, frame):
    expect_a_kick_after_a_try(field, frame)
    field.field = frame("blank")
    field.watch(None, 2 * FRAME, is_moving=False)
    field.field = frame("after_try_kick_1")
    assert field.watch(None, 1, is_moving=False) == 420
    assert field.game.clock.kick_due
    field.field = frame("after_try_kick_2")
    field.watch(None, FRAME, is_moving=False)
    assert not field.game.clock.kick_due


def test_nothing_on_a_try_is_a_kick(field, frame):
    field.scoreboard = frame("try_kicks_13_6")
    field.call_play()
    for name in ("kick_1", "kick_2", "referee", "kick_1", "try_report", "kick_2"):
        field.field = frame(name)
        field.watch(None, 2 * FRAME, is_moving=False)
    # Only the last pair is two field frames in a row after the try, and they are alike.
    assert field.game.clock.kick_due
    assert field.game.seconds_left == field.game.situation.seconds_left


@pytest.mark.parametrize("between", ["blank", "garbled_scoreboard", "toss_coin"])
def test_what_is_not_the_field_is_never_compared(field, frame, between):
    field.game.clock.expect_kick()
    for name in ("after_try_kick_1", between, "after_try_kick_1"):
        field.field = frame(name)
        field.watch(None, 2 * FRAME, is_moving=False)
    assert field.game.clock.kick_due


def test_the_change_from_a_score_screen_to_the_field_is_no_kick(field, frame):
    field.scoreboard = frame("one_frame_7_0")
    field.call_play()
    field.field = frame("kick_1")
    field.watch(None, 1, is_moving=False)
    assert field.game.clock.kick_due


def test_a_kick_is_found_though_no_clock_was_on_the_field(field, frame):
    field.game.clock.expect_kick()
    field.field = frame("opening_kick_1")
    field.watch(None, 1, is_moving=False)
    assert field.game.clock.kick_due
    field.field = frame("opening_kick_2")
    field.watch(None, FRAME, is_moving=False)
    assert not field.game.clock.kick_due
    # With "hide during gameplay action" on, the kick is the snap.
    assert field.game.after_snap
```

- [ ] **Step 2: Run and see them fail**

Run: `uv run pytest tests/unit/scorebug/test_toss.py tests/unit/scorebug/test_clock.py -k "dark or kick or try or field" --no-cov`
Expected: the new tests fail; nothing else does.

- [ ] **Step 3: Write `is_dark` and `is_blank`, and change `_read_field` and `_is_kick` to the reader's rule**

- [ ] **Step 4: Run both files in full**

Run: `uv run pytest tests/unit/scorebug/test_toss.py tests/unit/scorebug/test_clock.py --no-cov`
Expected: all pass, `test_display_takes_nothing_after_the_play_for_a_kick` and `test_display_counts_nothing_without_a_kick` unchanged.

- [ ] **Step 5: Commit**

`git commit -m "scorebug: watch for the kick on field frames only"`

---

### Task 3: The stadium screen

**Files:**
- Modify: `src/athc/scorebug/video/toss.py`, `src/athc/scorebug/teams.py`, `src/athc/scorebug/video/names.py`
- Create: label images in `src/athc/scorebug/images/` (cut from `stadium`)
- Test: `tests/unit/scorebug/test_toss.py`, `tests/unit/scorebug/test_teams.py`, `tests/unit/scorebug/test_names.py`
- Frames: `stadium`, `stadium_halftime`, `stadium_3com`

**Interfaces:**
- Produces, in `toss.py`:
  - `is_stadium(frame: Image, picture: Picture) -> bool`: the screen's fixed labels are at their places.
  - `cut_teams(frame: Image, picture: Picture) -> tuple[Image, Image, Image, Image]`: the pictures of the visitors' city, the visitors' nickname, the home city and the home nickname, in gray at game size.
- Produces, in `teams.py`:
  - `name_team(city_text: str, nickname_text: str) -> tuple[str, str]`: the city as `CITIES` spells it and the nickname in small letters, each empty where it is not clear. Capitals or not make no difference. A city is matched as `NameTracker` matches it (`CITY_LIKENESS`); a nickname is matched to that city's teams, or to all nicknames where the city is not clear; a nickname that exactly one city has gives that city.
- Produces, in `names.py`:
  - `NameTracker.settle(self, name: str) -> bool`: take a name that another screen has read, in place of whatever was settled; True if the settled name changed. An empty name changes nothing.

**Measure first.** The match of the labels on the three stadium frames at the player sizes the other limits were measured at, and in `in_bad_stream`; and the highest match on any frame of 48W2 and 48W7 that is not the stadium screen. Write both beside the limit.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize(
    ("name", "is_it"),
    [
        ("stadium", True),
        ("stadium_halftime", True),
        ("stadium_3com", True),
        ("halftime", False),
        ("gameplay", False),
        ("timeouts_3_1", False),
        ("toss_box_opening", False),
        ("blank", False),
    ],
)
def test_knows_the_stadium_screen(frame, name, is_it):
    assert is_stadium(frame(name), WHOLE) is is_it


def test_knows_the_stadium_screen_in_a_bad_stream(in_bad_stream):
    assert is_stadium(in_bad_stream("stadium"), Picture(0, 0, 1.3))


@pytest.mark.parametrize(
    ("name", "teams"),
    [
        ("stadium", [("Washington", "redskins"), ("Philadelphia", "eagles")]),
        ("stadium_3com", [("Chicago", "cardinals"), ("San Francisco", "49ers")]),
    ],
)
def test_windows_reads_the_teams_of_a_real_stadium_screen(frame, name, teams):
    away_city, away_nick, home_city, home_nick = (
        read_text(image) for image in cut_teams(frame(name), WHOLE)
    )
    assert [name_team(away_city, away_nick), name_team(home_city, home_nick)] == teams
```

In `tests/unit/scorebug/test_teams.py`:

```python
@pytest.mark.parametrize(
    ("city", "nickname", "team"),
    [
        ("WASHINGTON", "REDSKINS", ("Washington", "redskins")),
        ("washington", "Redskins", ("Washington", "redskins")),
        ("*TPH I LAPE_LPHW", "EAGLES", ("Philadelphia", "eagles")),
        ("NEW YORK", "JETS", ("New York", "jets")),
        ("NEW YORK", "", ("New York", "")),
        ("", "RAIDERS", ("", "raiders")),
        ("PHILADELPHIA", "SMUDGE", ("Philadelphia", "")),
        ("", "", ("", "")),
    ],
)
def test_names_a_team_from_the_stadium_screen(city, nickname, team):
    assert name_team(city, nickname) == team
```

In `tests/unit/scorebug/test_names.py`: `settle("Washington")` on a fresh tracker returns True and sets `name`; the same again returns False; `settle("")` returns False and keeps the name; `settle("Denver")` after that returns True and the name is Denver.

- [ ] **Step 2: Run and see them fail**

Run: `uv run pytest tests/unit/scorebug/test_toss.py tests/unit/scorebug/test_teams.py tests/unit/scorebug/test_names.py -k "stadium or names_a_team or settle" --no-cov`

- [ ] **Step 3: Implement `is_stadium`, `cut_teams`, `name_team` and `NameTracker.settle`**

The labels are compared the way `screens._match` compares the halftime label. If the reader cannot read a word on its photo background as it is, clean the cut first (the words are white or yellow and brighter than what is behind them); the test with real frames decides.

- [ ] **Step 4: Run the three files in full**

- [ ] **Step 5: Commit**

`git commit -m "scorebug: know the stadium screen and read its teams"`

---

### Task 4: The sentence box of the coin toss

**Files:**
- Modify: `src/athc/scorebug/video/toss.py`
- Test: `tests/unit/scorebug/test_toss.py`
- Frames: `toss_box_opening`, `toss_box_halftime`, `toss_box_overtime`

**Interfaces:**
- Produces, in `toss.py`:

```python
class Choice(Enum):
    RECEIVE = "receive"
    KICK = "kick"
    GOAL = "goal"


@dataclass(frozen=True)
class Toss:
    """What the sentence box says: the city that chose, and what it chose."""

    city: str
    choice: Choice


def has_box(frame: Image, picture: Picture) -> bool: ...
def has_square(frame: Image, picture: Picture) -> bool: ...
def cut_box(frame: Image, picture: Picture) -> Image: ...
def parse_toss(text: str) -> Toss | None: ...
def away_kicks(toss: Toss, away: str | None, home: str | None) -> bool | None: ...
```

- `has_box`: the gray sentence box is at its place; only asked on a dark frame, and cheap enough for every such frame.
- `has_square`: the square of the referee and the coin is on screen, in the middle above the boxes; only asked on a dark frame. Whatever is in it, it is bright where a coin toss without it is black. The halftime menu sits higher than the other boxes, so only the part of the square that no box reaches is looked at.
- `cut_box`: the text of the box, without its two buttons, for the text reader.
- `parse_toss`: the city is what stands between the last colon, if any, and "chooses to"; None if the text has no "chooses to" followed by receive, kick or defend. Small reading slips in the rest of the text do not matter.
- `away_kicks`: True if the visitors kick, False if the home team does, None if the box does not tell. `RECEIVE`: the other team kicks. `KICK`: the city itself. `GOAL`: None. The city is matched to `away` and `home` with `CITY_LIKENESS`; None if it matches neither or both, or if either is None.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize(
    ("text", "toss"),
    [
        (
            "U'RSHINGTON: Philadelphia chooses to receive. Choose goal to defend.",
            Toss("Philadelphia", Choice.RECEIVE),
        ),
        (
            "PHILRDELPHIR: Washington chooses to receive. Choose qoal to defend.",
            Toss("Washington", Choice.RECEIVE),
        ),
        (
            "Philadelphia chooses to receive. Choose goal to defend.",
            Toss("Philadelphia", Choice.RECEIVE),
        ),
        (
            "DENVER: San Francisco chooses to kick. Choose goal to defend.",
            Toss("San Francisco", Choice.KICK),
        ),
        (
            "DENVER: Jacksonville chooses to defend North goal. Choose to receive or kick?",
            Toss("Jacksonville", Choice.GOAL),
        ),
        ("WASHINGTON", None),
        ("Receive Kick Defend North goal Defend South goal", None),
        ("", None),
    ],
)
def test_reads_the_sentence(text, toss):
    assert parse_toss(text) == toss


@pytest.mark.parametrize(
    ("toss", "away", "home", "kicks"),
    [
        (Toss("Philadelphia", Choice.RECEIVE), "Washington", "Philadelphia", True),
        (Toss("Washington", Choice.RECEIVE), "Washington", "Philadelphia", False),
        (Toss("Washington", Choice.KICK), "Washington", "Philadelphia", True),
        (Toss("Philadelphia", Choice.KICK), "Washington", "Philadelphia", False),
        (Toss("Phi1adelphia", Choice.KICK), "Washington", "Philadelphia", False),
        (Toss("Washington", Choice.GOAL), "Washington", "Philadelphia", None),
        (Toss("Denver", Choice.RECEIVE), "Washington", "Philadelphia", None),
        (Toss("New York", Choice.RECEIVE), "New York", "New York", None),
        (Toss("Washington", Choice.RECEIVE), None, "Philadelphia", None),
        (Toss("Washington", Choice.RECEIVE), "Washington", None, None),
    ],
)
def test_tells_who_kicks(toss, away, home, kicks):
    assert away_kicks(toss, away, home) is kicks


@pytest.mark.parametrize(
    ("name", "there"),
    [
        ("toss_box_opening", True),
        ("toss_box_halftime", True),
        ("toss_box_overtime", True),
        ("toss_coin", False),
        ("toss_heads_tails", False),
        ("toss_menu", False),
        ("blank", False),
    ],
)
def test_knows_the_sentence_box(frame, name, there):
    assert has_box(frame(name), WHOLE) is there


@pytest.mark.parametrize(
    ("name", "there"),
    [
        ("toss_box_opening", True),
        ("toss_box_overtime", True),
        ("toss_heads_tails", True),
        ("toss_coin", True),
        ("toss_box_halftime", False),
        ("blank", False),
    ],
)
def test_knows_the_square_of_the_coin(frame, name, there):
    assert has_square(frame(name), WHOLE) is there


@pytest.mark.parametrize(
    ("name", "city"),
    [
        ("toss_box_opening", "Philadelphia"),
        ("toss_box_halftime", "Washington"),
        ("toss_box_overtime", "Philadelphia"),
    ],
)
def test_windows_reads_a_real_box(frame, name, city):
    text = read_text(cut_box(frame(name), WHOLE))
    assert parse_toss(text) == Toss(city, Choice.RECEIVE)
```

Also one test that the box is still known and read in `in_bad_stream("toss_box_opening")` with `Picture(0, 0, 1.3)`. If the text reader cannot read it there, say so in the report and in the design's limits; do not weaken the test on clean frames.

- [ ] **Step 2: Run and see them fail**

Run: `uv run pytest tests/unit/scorebug/test_toss.py -k "sentence or who_kicks or box" --no-cov`

- [ ] **Step 3: Implement the four functions**, with the box's place and limits measured as in Task 2.

- [ ] **Step 4: Run `tests/unit/scorebug/test_toss.py` in full**

- [ ] **Step 5: Commit**

`git commit -m "scorebug: read who kicks from the coin toss"`

---

### Task 5: Find the game picture on the stadium screen

**Files:**
- Modify: `src/athc/scorebug/video/locate.py` (`find_picture`, a second `Landmark`)
- Test: `tests/unit/scorebug/test_locate.py`, `tests/unit/scorebug/test_watcher.py`

**Interfaces:**
- `find_picture(frame: Image) -> Picture | None`: unchanged signature; tries the scoreboard, then the stadium screen.

The place found must be as exact as the scoreboard's, because the first score screen may be up for two frames and is read with this picture. The two RECORD labels are far apart, which fixes the scale. If `Landmark` with its column parts does not fit two labels in opposite corners, widen it; keep the scoreboard's search as it is.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize(
    ("name", "scale", "left", "top"),
    [
        ("stadium", 2.25, 267, 0),  # full screen
        ("stadium_3com", 1.5, 203, 143),
        ("stadium_halftime", 0.9, 50, 130),
    ],
)
def test_finds_the_picture_on_the_stadium_screen(in_window, name, scale, left, top):
    window = in_window(name, scale, left, top)
    picture = find_picture(window)
    assert picture is not None
    assert picture.scale == pytest.approx(scale, rel=0.01)
    assert picture.left == pytest.approx(left, abs=2)
    assert picture.top == pytest.approx(top, abs=2)
```

`test_finds_nothing_without_a_scoreboard` (the `gameplay` frame) and `test_finds_nothing_on_other_pages` must pass unchanged. Add `toss_coin` and `blank` to the frames in which nothing is found.

In `tests/unit/scorebug/test_watcher.py`: a watcher with no picture that is given the `stadium` window through `find_and_read` has a picture afterwards, and then reads a `one_frame_7_0` window at the same place as a score of 7 to 0 in a single `take`.

- [ ] **Step 2: Run and see them fail**

Run: `uv run pytest tests/unit/scorebug/test_locate.py tests/unit/scorebug/test_watcher.py -k "stadium" --no-cov`

- [ ] **Step 3: Add the stadium landmark to the search**

Time `find_picture` on a 1920 x 1080 window with no game in it, before and after, and write both numbers in the report. It runs on the side thread once a second while nothing is found.

- [ ] **Step 4: Run both files in full**

- [ ] **Step 5: Commit**

`git commit -m "scorebug: find the game picture on the stadium screen"`

---

### Task 6: The stadium screen and the coin toss set the game up

**Files:**
- Modify: `src/athc/scorebug/video/reader.py` (`GameReader`), `src/athc/scorebug/video/situation.py` (`SituationTracker`), `src/athc/scorebug/tracker.py` (`ScoreTracker`)
- Test: `tests/unit/scorebug/test_toss.py`, `tests/unit/scorebug/test_situation.py`, `tests/unit/scorebug/test_tracker.py`

**Interfaces:**
- Consumes: everything Tasks 1 to 4 produce.
- Produces, on `SituationTracker`:

```python
def start_after_toss(self, away_kicks: bool | None, *, adds_quarter: bool) -> None:
    """Take in a coin toss: 15:00, three timeouts each, no down, the kicker's ball."""
```

  With `adds_quarter`, a known quarter goes up by one, never past `OVERTIME`, and an unknown one stays unknown. Without it the quarter is left alone. The start of a game sets the quarter to 0 first, so it comes out as 1.
- Produces, on `ScoreTracker`:
  - `assume(self, score: Score) -> None`: show a score that no score screen has confirmed. The next read that differs replaces it at once, likely or not; from then on the tracker is as it was.
- Produces, on `GameReader`:
  - `toss_up: bool = False`: the last frame was the stadium screen or the coin toss, or a blank frame right after one. Set by `is_stadium`, and by a frame that `is_dark` and not `is_blank`; a blank frame leaves it as it is; the field or a score screen clears it.
  - `away_nickname: str = ""` and `home_nickname: str = ""`, from the stadium screen, passed on in `display`.
  - `is_playing` is also true from a read coin toss until the next play is over or a score screen shows.

**What `GameReader.read` does on these screens:**
- **Stadium screen:** the four words are read, each with a `TextReader` of its own so a still screen is read once. `name_team` names both teams. A city that is clear goes to `away_name.settle` or `home_name.settle`; a nickname that is clear is kept. Nothing else changes. The reader remembers that the stadium screen was seen, for as long as `toss_up` holds.
- **Sentence box** (`is_dark` and `has_box`): the text is read with a `TextReader`, then `parse_toss`. If it gives a `Toss`:
  - **the start of a game** is: `has_square`, and either the stadium screen was seen while `toss_up` held or the game has no score yet. Then the score and everything in `situation` are forgotten, the quarter counts as 0, and the score is `assume(Score(0, 0))`;
  - `situation.start_after_toss(away_kicks(toss, away_name.name, home_name.name), adds_quarter=...)`; the quarter is added once, and not again until a trustworthy score screen has been read;
  - the play that is due is a kickoff: `clock.expect_kick()`, and `play` is `Play.KICKOFF`;
  - what was known of the last play is out of date: no play clock, no report (`report_up` False), no injury message, `after_snap` False.
- **While `toss_up`** a frame is not the field for the kick (Task 2's rule gets this one more case).
- **After a try is over** `GameReader.play` is `Play.KICKOFF`, following `clock.play`.

- [ ] **Step 1: Write the failing tests**

In `tests/unit/scorebug/test_situation.py`:

```python
@pytest.mark.parametrize(
    ("before", "after"),
    [(None, None), (0, 1), (1, 2), (2, 3), (4, OVERTIME), (OVERTIME, OVERTIME)],
)
def test_a_coin_toss_adds_a_quarter(before, after):
    tracker = SituationTracker(before, 17, 1, 0, 3, 7, True)
    tracker.start_after_toss(False, adds_quarter=True)
    assert tracker == SituationTracker(after, 900, 3, 3, None, None, False)


def test_a_coin_toss_seen_again_adds_none():
    tracker = SituationTracker(3, 899, 2, 3, None, None, None)
    tracker.start_after_toss(True, adds_quarter=False)
    assert tracker == SituationTracker(3, 900, 3, 3, None, None, True)
```

In `tests/unit/scorebug/test_tracker.py`:

```python
def test_an_assumed_score_gives_way_at_once():
    tracker = ScoreTracker()
    tracker.assume(Score(0, 0))
    assert tracker.score == Score(0, 0)
    # From 0 to 0 this is no likely score, but nothing had confirmed the 0 to 0.
    assert tracker.update(Score(18, 14))
    assert tracker.score == Score(18, 14)
    # From here on an unlikely score needs two reads again.
    assert not tracker.update(Score(40, 14))
    assert tracker.update(Score(40, 14))


def test_an_assumed_score_that_is_read_is_confirmed():
    tracker = ScoreTracker()
    tracker.assume(Score(0, 0))
    assert not tracker.update(Score(0, 0))
    assert not tracker.update(Score(18, 14))
    assert tracker.score == Score(0, 0)
```

In `tests/unit/scorebug/test_toss.py`, with a helper that reads frames in order through a `GameReader` (time patched as `Field` in `tests/unit/scorebug/test_clock.py` does; the real text reader):

```python
def test_the_opening_of_a_game(game, frame):
    game.show("stadium")
    assert (game.reader.away_name.name, game.reader.home_name.name) == (
        "Washington",
        "Philadelphia",
    )
    assert (game.reader.away_nickname, game.reader.home_nickname) == (
        "redskins",
        "eagles",
    )
    assert game.reader.display is None
    assert game.reader.toss_up
    game.show("toss_heads_tails", "toss_menu")
    assert game.reader.display is None
    game.show("toss_box_opening")
    display = game.reader.display
    assert str(display) == "Washington 0, Philadelphia 0"
    assert (display.quarter, display.seconds_left) == (1, 900)
    assert (display.away_timeouts, display.home_timeouts) == (3, 3)
    assert (display.down, display.to_go) == (None, None)
    assert display.away_has_ball is True
    assert display.play is Play.KICKOFF
    assert game.reader.toss_up
    assert game.reader.is_playing
    game.show("toss_coin", "blank")
    assert game.reader.toss_up
    game.show("opening_kick_1")
    assert not game.reader.toss_up
    assert game.reader.clock.kick_due
    game.show("opening_kick_1", "opening_kick_2")
    assert not game.reader.clock.kick_due
    assert game.reader.display.seconds_left == 900


def test_the_second_half(game, frame):
    game.show("score_18_14")
    quarter = game.reader.situation.quarter
    game.show("halftime", "stadium_halftime")
    # The stadium screen names the teams and leaves the rest alone.
    assert str(game.reader.display) == "Washington 18, Philadelphia 14"
    assert game.reader.situation.quarter == quarter
    game.show("toss_box_halftime")
    assert str(game.reader.display) == "Washington 18, Philadelphia 14"
    assert game.reader.situation.quarter == quarter + 1
    assert game.reader.display.seconds_left == 900
    # Washington chose to receive, so the home team kicks.
    assert game.reader.display.away_has_ball is False


def test_a_coin_toss_with_unknown_teams_gives_no_one_the_ball(game, frame):
    game.show("score_18_14")  # its cities are not the box's
    game.show("toss_box_halftime")
    display = game.reader.display
    assert display.away_has_ball is None
    assert (display.seconds_left, display.away_timeouts, display.home_timeouts) == (
        900,
        3,
        3,
    )
    assert game.reader.clock.kick_due
```

These tests name `score_18_14` and `timeouts_3_1` as score screens with a known quarter below the 4th. If one of them does not read so, use another real score screen from `tests/unit/scorebug/data/frames/` that does, and keep every assertion.

At the start of a game the reader sets the quarter to 0 and adds one every time the box is read, which always gives 1. Any other coin toss adds once.

```python
def test_a_coin_toss_counts_once(game, frame):
    game.show("timeouts_3_1")
    quarter = game.reader.situation.quarter
    game.show("toss_box_overtime", "toss_box_overtime", "toss_coin")
    game.show("overtime_field", "toss_box_overtime", "toss_coin", "toss_box_overtime")
    assert game.reader.situation.quarter == quarter + 1


def test_the_start_of_a_game_counts_once(game, frame):
    game.show("stadium", "toss_box_opening", "toss_box_opening", "toss_coin")
    game.show("opening_kick_1", "toss_box_opening", "toss_coin", "toss_box_opening")
    assert game.reader.situation.quarter == 1


def test_a_coin_toss_counts_again_after_a_score_screen(game, frame):
    game.show("timeouts_3_1")
    quarter = game.reader.situation.quarter
    game.show("toss_box_halftime", "overtime_field", "timeouts_3_1")
    assert game.reader.situation.quarter == quarter
    game.show("toss_box_overtime")
    assert game.reader.situation.quarter == quarter + 1


def test_overtime(game, frame):
    game.show("timeouts_3_1")
    score = str(game.reader.display)
    game.reader.situation.quarter = 4
    game.show("toss_box_overtime", "garbled_scoreboard", "blank", "overtime_field")
    assert game.reader.situation.quarter == OVERTIME
    assert str(game.reader.display) == score
    assert game.reader.display.seconds_left == 900
    assert game.reader.clock.kick_due
    assert not game.reader.toss_up


def test_a_game_that_is_watched_again_starts_over(game, frame):
    game.show("score_18_14", "gameplay")
    game.show("stadium", "toss_heads_tails", "toss_box_opening")
    display = game.reader.display
    assert str(display) == "Washington 0, Philadelphia 0"
    assert display.quarter == 1
    # The first score screen is believed at once, though 18 to 14 is no likely step.
    game.show("opening_kick_1", "score_18_14")
    assert (game.reader.display.away_points, game.reader.display.home_points) == (
        18,
        14,
    )


def test_a_coin_toss_without_the_square_never_starts_a_game(game, frame):
    game.show("toss_box_halftime")
    assert game.reader.display is None
    assert game.reader.situation.quarter is None
    assert game.reader.situation.seconds_left == 900
    assert game.reader.clock.kick_due


def test_the_stadium_screen_of_the_second_half_starts_no_game(game, frame):
    game.show("score_18_14", "halftime", "stadium_halftime", "toss_menu")
    game.show("toss_box_halftime")
    assert (game.reader.display.away_points, game.reader.display.home_points) == (
        18,
        14,
    )


def test_an_unknown_quarter_stays_unknown(game, frame):
    game.show("timeouts_3_1")
    game.reader.situation.quarter = None
    game.show("toss_box_halftime")
    assert game.reader.situation.quarter is None
    assert game.reader.display.seconds_left == 900


def test_a_blank_frame_alone_changes_nothing(game, frame):
    game.show("timeouts_3_1", "gameplay", "blank")
    assert not game.reader.toss_up
    game.show("gameplay")
    assert not game.reader.toss_up


def test_the_stadium_screen_is_never_compared_for_a_kick(game, frame):
    game.reader.clock.expect_kick()
    game.show("after_try_kick_1", "stadium", "after_try_kick_1")
    assert game.reader.clock.kick_due


def test_a_coin_toss_ends_what_was_left_of_the_last_play(game, frame):
    game.show("timeouts_3_1", "gameplay", "play_report")
    assert game.reader.report_up
    game.show("toss_box_overtime")
    assert not game.reader.report_up
    assert not game.reader.after_snap
    assert game.reader.display.play_clock is None
```

`toss_menu` is cut at the start of the game and has the square; `test_the_stadium_screen_of_the_second_half_starts_no_game` only needs a coin-toss frame there, and the box that is read has none.

- [ ] **Step 2: Run and see them fail**

Run: `uv run pytest tests/unit/scorebug/test_toss.py tests/unit/scorebug/test_situation.py -k "toss or opening or second_half or overtime or blank or quarter" --no-cov`

- [ ] **Step 3: Implement `start_after_toss`, `assume` and the reading of both screens in `GameReader`**

- [ ] **Step 4: Run `tests/unit/scorebug/test_toss.py`, `tests/unit/scorebug/test_situation.py`, `tests/unit/scorebug/test_tracker.py` and `tests/unit/scorebug/test_clock.py` in full**

- [ ] **Step 5: Commit**

`git commit -m "scorebug: the coin toss sets quarter, clock, timeouts and ball"`

---

### Task 7: Stay away on these screens, and be back with the field

**Files:**
- Modify: `src/athc/scorebug/video/watcher.py` (`in_the_way`), `src/athc/scorebug/app.py` (nicknames)
- Test: `tests/unit/scorebug/test_screens.py`, `tests/unit/scorebug/test_app.py`

**Interfaces:**
- Consumes: `GameReader.toss_up`, `GameReader.is_playing`, `Display.away_nickname`, `Display.home_nickname` (Task 6).
- `Watcher.in_the_way` is also true while `game.toss_up`.
- `App._follow`: the video's title names the teams where it has them (`find_nicknames`); where it has none, the nicknames already in the display stay.

- [ ] **Step 1: Write the failing tests**

In `tests/unit/scorebug/test_screens.py`, beside `test_score_is_in_the_way_only_off_the_field`, with a located watcher and frames shown through `take`:

```python
def test_the_break_ends_with_a_read_coin_toss(in_window):
    watcher = located_watcher(in_window, "score_18_14")
    for name in ("halftime", "stadium_halftime", "toss_menu"):
        watcher.take(in_window(name, 1.5, 203, 143))
        assert watcher.in_the_way
    watcher.take(in_window("toss_box_halftime", 1.5, 203, 143))
    assert not watcher.on_break
    assert watcher.in_the_way  # the box is where the scorebug sits
    watcher.take(in_window("blank", 1.5, 203, 143))
    assert watcher.in_the_way
    watcher.take(in_window("opening_kick_1", 1.5, 203, 143))
    assert not watcher.in_the_way


def test_a_coin_toss_that_is_not_read_keeps_the_break(in_window):
    watcher = located_watcher(in_window, "score_18_14")
    for name in ("halftime", "stadium_halftime", "toss_menu", "opening_kick_1"):
        watcher.take(in_window(name, 1.5, 203, 143))
    assert watcher.on_break
    assert watcher.in_the_way


def test_a_blank_frame_does_not_hide_the_score(in_window):
    watcher = located_watcher(in_window, "timeouts_3_1")
    watcher.take(in_window("gameplay", 1.5, 203, 143))
    assert not watcher.in_the_way
    watcher.take(in_window("blank", 1.5, 203, 143))
    assert not watcher.in_the_way
```

`located_watcher` stands for however that file sets a watcher up today; use its own helper.

In `tests/unit/scorebug/test_app.py`: a display that carries `away_nickname="redskins"`, `home_nickname="eagles"` is shown with those when the video's title names no teams, and with the title's when it does (the existing test at the `("dolphins", "chargers")` assertion stays as it is).

- [ ] **Step 2: Run and see them fail**

Run: `uv run pytest tests/unit/scorebug/test_screens.py tests/unit/scorebug/test_app.py -k "coin_toss or blank or nickname" --no-cov`

- [ ] **Step 3: Implement**

- [ ] **Step 4: Run both files in full, then `tests/unit/scorebug/test_youtube.py` and `tests/unit/scorebug/test_watcher.py`**

- [ ] **Step 5: Commit**

`git commit -m "scorebug: stay away on the coin toss and be back with the field"`

---

### Task 8: Run the real games

Nothing in the project changes here unless the runs show a fault. The scripts stay in the scratchpad.

- [ ] **Step 1: Write a script that runs one video through `GameReader`** as `watch_opening.py` does (the picture found by `find_picture` on the first frame where it succeeds, time patched to the video's), and prints: when the teams became known and what they are; every change of `toss_up`; the display right after each coin toss; and the time of every kick, meaning every frame, off the score screen, in which `clock.kick_due` goes from True to False.

- [ ] **Step 2: Run it on 48W2 and 48W7 and check against the spec's "Done looks like"**

Expected on 48W2: teams Washington and Philadelphia from the stadium screen near 14 s; after the coin toss 1st quarter, 15:00, 0 to 0, 3 timeouts each, the visitors with the ball, a kickoff; `toss_up` False from the first field frame; a kick at 30.13 s. At halftime the 3rd quarter with the home team kicking. Before overtime, overtime, 15:00, the visitors kicking, and a kick at 2679.97 s. Expected on 48W7: a kick at 221.37 s. The kickoff at 687.73 s, after a field goal with no score screen, is not found: nothing sets the flag there.

- [ ] **Step 3: Run the same script from the main checkout** (`<main checkout>`, which is still the old code; a variant of the script that only prints the kicks) **and from the worktree, on all seven games, in the background**

Expected: every kick the old code prints, the new code prints at the same frame. The new code prints more: three of the four kickoffs that were missed (48W2 at 30.13 s and 2679.97 s, 48W7 at 221.37 s), and none on a try. Every extra kick is looked at by eye on a sheet of frames.

Also print, for every sentence box that is read, whether the square was on screen. Expected: yes at every start and before every overtime, no at every halftime. If one halftime has it, stop and report: the start of a game cannot be told this way then.

- [ ] **Step 4: If a run shows a fault,** write a failing test from the real frames first, then fix it, in the task's own files. If it cannot be fixed inside this design, stop and report what was seen, with the times.

- [ ] **Step 5: Write the numbers into the report** and, where a limit was measured anew, beside its constant. Commit any fix with its test.

---

### Task 9: Documents

**Files:**
- Modify: `docs/design/scorebug.md`, `tests/unit/scorebug/data/frames/README.md`, `README.md` and `docs/usage/scorebug.txt` where they say when the scorebug shows

- [ ] **Step 1: Read `docs/design/scorebug.md` end to end and bring it up to date**

- Step 2, "Find the game": the stadium screen gives the place too.
- Step 6: how the coin toss sets quarter, clock, timeouts and ball; the kick-expected flag in the owner's words (what sets it, what clears it); that black frames are skipped; that a try's kickoff needs no score screen; that the kick no longer waits for the clock.
- Step 7: the teams also come from the stadium screen.
- Step 9: the scorebug stays away on the stadium screen and the coin toss, is back with the field after a read coin toss, and does not blink for a black frame.
- Limits: remove "A kickoff is known only from its score screen ... 4 of 73"; keep "The first kickoff of a game is not counted"; add the spec's new limits and the numbers from Task 8.

- [ ] **Step 2: Check `README.md`, `docs/usage/scorebug.txt` and `TODO.md`** for anything this change makes untrue, and fix only that.

- [ ] **Step 3: Run the four checks, one per call, and commit**

`git commit -m "scorebug: document the coin toss and the kick-expected flag"`

---

### Task 10: Review

- [ ] **Step 1: One fresh reviewer checks the whole branch against the spec and this plan,** on Opus at high effort: `git diff main...HEAD`. It gets the spec, the plan and the Review Focus, not a summary of what was done.
- [ ] **Step 2: Fix every issue it finds that is right,** major and minor alike, each with a test where it is behaviour. Say for each finding that is not fixed why not.
- [ ] **Step 3: Run the four checks again, one per call. Commit. Report back and stop; do not merge.**
