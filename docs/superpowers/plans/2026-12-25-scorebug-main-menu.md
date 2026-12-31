# Scorebug Main Menu Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On the game's main menu the score hides, its clock stops, and the game that was left is forgotten.

**Architecture:** `screens.py` knows the main menu by its label, the way it knows halftime and results. `Watcher.take` asks it for every frame and, on the menu, swaps the game for a new `GameReader`, which has nothing to show. `App` hands a remembered game out only once, so a forgotten one cannot come back.

**Tech Stack:** Python 3.13, OpenCV, numpy, pytest, ruff, pyright, uv.

**Spec:** `docs/superpowers/specs/2026-12-25-scorebug-main-menu-design.md`

## Global Constraints

- The prompt "OK to quit the game? (Y/N)" is not looked for, and the scorebug never shuts itself down.
- The place of the game picture is kept on the main menu: `Watcher.picture` and `Watcher._sides` stay.
- Tests first, on real frames. A limit gets a test at the limit and one just below it.
- Never change an expected result, fixture or assertion to make a failing test pass. The code is wrong then: find the cause, and if a test would have to change, stop and report.
- The test frame `menu` is the LEAGUE PLAY screen, not the main menu. It has the same green tab with other words, and existing tests keep the score up on it. That stays so.
- The four checks, from the worktree's root, one command per call, never chained: `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`. All four green before the work is called done. Never run any of them before the first change. A single test is run with `--no-cov`.
- Every text file is UTF-8 with CRLF line endings and a final newline.
- Commit messages are one line, no body, and never mention an AI tool. No Co-Authored-By trailer.
- Work only on the branch `worktree-scorebug-main-menu`, in its worktree. Never commit to main. Do not merge.
- Comments say why, not what. Docs are very simple and high-level.

## Review Focus

- Another screen of the game's menus, with the same green tab at the top right: it is not the main menu, and a score stays. (Task 1: `menu` at every size and in a bad stream.)
- Any frame of a running game taken for the menu, even once, would lose the score: none may be. (Task 1: every other full frame in `tests/unit/scorebug/data/frames`.)
- Windows breaks off the capture after the menu was seen: the game that was left does not come back. (Task 2, in `test_app.py`.)
- The user sits on the menu for more than ten seconds before the next game: the picture does not count as lost. (Task 2: the place is kept.)
- The menu right after the results screen: the break is over too, so nothing of it hangs over the next game. (Task 2.)

---

### Task 1: Know the main menu

**Files:**
- Create: `tests/unit/scorebug/data/frames/main_menu.png`, `src/athc/scorebug/images/main_menu.png`
- Modify: `src/athc/scorebug/video/screens.py`, `tests/unit/scorebug/data/frames/README.md`
- Test: `tests/unit/scorebug/test_screens.py`

**Interfaces:**
- Consumes: `screens._match(frame, picture, name, x, y) -> float`
- Produces: `screens.is_main_menu(frame: Image, picture: Picture) -> bool`, `screens.MIN_MAIN_MENU_MATCH: float`

- [ ] **Step 1: Make the test frame**

The source is the owner's screenshot of the main menu; its path comes with the brief. The game picture in it is at `Picture(left=-1.9681773825235727, top=4.306225535170029, scale=1.0486528729407532)`, which is where the scorebug's log had it in that window. Warp it to 616 x 480 in color, with the same transform as `Picture.cut` (which returns gray). The scorebug itself is in the screenshot, at the bottom: black out every row from 415 down. Save it as `tests/unit/scorebug/data/frames/main_menu.png` and look at it: the title bar must end at row 21, as in `tests/unit/scorebug/data/frames/menu.png`.

Add to `tests/unit/scorebug/data/frames/README.md`: what `main_menu` is, that it is a screenshot of the game's own window, and why its bottom is black.

- [ ] **Step 2: Cut the label**

Cut the words MAIN MENU out of that frame, in gray, with only the green of the tab around them: by eye about x 500, y 22, 96 x 20. All letters must be inside. Save as `src/athc/scorebug/images/main_menu.png`. Its exact x and y are the place used in Step 5.

- [ ] **Step 3: Write the failing tests**

```python
SIZES = [0.7, 1, 1.5, 2.25]


@pytest.mark.parametrize(("name", "is_it"), [("main_menu", True), ("menu", False)])
@pytest.mark.parametrize("scale", SIZES)
def test_knows_the_main_menu(in_window, name, is_it, scale):
    screen, picture = in_window(name, scale, 100, 0), Picture(100, 0, scale)
    assert is_main_menu(screen, picture) is is_it


@pytest.mark.parametrize(("name", "is_it"), [("main_menu", True), ("menu", False)])
def test_knows_the_main_menu_in_a_bad_stream(in_bad_stream, name, is_it):
    assert is_main_menu(in_bad_stream(name), Picture(0.15, 0.15, 1.3)) is is_it


def test_no_other_frame_is_the_main_menu(frame):
    names = {file.stem for file in FRAMES.glob("*.png")} - {"main_menu"}
    whole = [name for name in names if frame(name).shape[:2] == (480, 616)]
    assert "gameplay" in whole
    assert [name for name in whole if is_main_menu(frame(name), WHOLE)] == []


@pytest.mark.parametrize(
    ("match", "is_it"),
    [(MIN_MAIN_MENU_MATCH, True), (MIN_MAIN_MENU_MATCH - 0.01, False)],
)
def test_the_main_menu_needs_a_good_match(monkeypatch, frame, match, is_it):
    monkeypatch.setattr(screens, "best_match", lambda *_: (match, 0, 0))
    assert is_main_menu(frame("gameplay"), WHOLE) is is_it
```

`FRAMES` is the folder `tests/unit/scorebug/data/frames`, as in `conftest.py`.

- [ ] **Step 4: Run them to see them fail**

Run: `uv run pytest tests/unit/scorebug/test_screens.py --no-cov -k main_menu`
Expected: an ImportError for `is_main_menu`.

- [ ] **Step 5: Implement `is_main_menu(frame: Image, picture: Picture) -> bool` in `screens.py`**

One `_match` of `main_menu.png` at its place, against `MIN_MAIN_MENU_MATCH`. Measure the limit: take the lowest match on `main_menu` (all four sizes and the bad stream) and the highest on everything else in the tests above, and set the limit halfway between, to two decimals. Write both numbers beside the constant, as the other limits have them. If they are less than 0.2 apart, stop and report. Mention the main menu in the module's docstring.

- [ ] **Step 6: Run them to see them pass**

Run: `uv run pytest tests/unit/scorebug/test_screens.py --no-cov`
Expected: all pass.

- [ ] **Step 7: Commit**

```powershell
git add src/athc/scorebug/video/screens.py src/athc/scorebug/images/main_menu.png tests/unit/scorebug/test_screens.py tests/unit/scorebug/data/frames/main_menu.png tests/unit/scorebug/data/frames/README.md
git commit -m "scorebug: know the game's main menu"
```

### Task 2: Forget the game on the main menu

**Files:**
- Modify: `src/athc/scorebug/video/watcher.py` (`Watcher.take`), `src/athc/scorebug/app.py` (`App._find_game`, `App._watch`), `docs/design/scorebug.md`, `README.md`
- Test: `tests/unit/scorebug/test_watcher.py`, `tests/unit/scorebug/test_app.py`

**Interfaces:**
- Consumes: `screens.is_main_menu(frame, picture) -> bool`
- Produces: nothing new; `Watcher.display` is None from the main menu until the next game is read.

- [ ] **Step 1: Write the failing tests for the watcher**

```python
PLACE = (1.5, 203, 143)


def test_the_main_menu_forgets_the_game(in_window):
    watcher = Watcher()
    located(watcher, in_window("final_28_14", *PLACE))
    watcher.take(in_window("one_frame_7_0", *PLACE))
    watcher.take(in_window("gameplay", *PLACE))
    assert str(watcher.display) == "Denver 7, Minnesota 0"
    picture, menu = watcher.picture, in_window("main_menu", *PLACE)
    for _ in range(2):
        assert not watcher.take(menu)
        assert watcher.display is None
    # Its place is kept, so the next game needs no new search.
    watcher.locate(menu)
    assert watcher.picture == picture
    assert watcher._missing_since is None
    # A game that is resumed shows its score at once.
    assert watcher.take(in_window("one_frame_14_3", *PLACE))
    assert str(watcher.display) == "Denver 14, Minnesota 3"


def test_a_new_game_after_the_main_menu_starts_clean(in_window):
    watcher = Watcher()
    located(watcher, in_window("final_28_14", *PLACE))
    watcher.take(in_window("final_28_14", *PLACE))
    names = "main_menu", "stadium", "toss_heads_tails", "toss_menu", "toss_box_opening"
    for name in names:
        watcher.take(in_window(name, *PLACE))
    display = watcher.display
    assert display is not None
    assert str(display) == "Washington 0, Philadelphia 0"
    assert (display.quarter, display.seconds_left) == (1, 900)


def test_the_main_menu_ends_a_break(in_window):
    watcher = Watcher()
    located(watcher, in_window("final_28_14", *PLACE))
    watcher.take(in_window("results", *PLACE))
    assert watcher.on_break
    watcher.take(in_window("main_menu", *PLACE))
    assert not watcher.on_break
```

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/unit/scorebug/test_watcher.py --no-cov -k main_menu`
Expected: three failures, on `display is None`, on the score, and on `on_break`.

- [ ] **Step 3: Implement it in `Watcher.take`**

Right after the check for `picture is None or self.paused`: on the main menu, with the lock held, set `self.game` to a new `GameReader` and `self.on_break` to False, and return False. Not `new_game()`: that is for another video, and clears `_sides`, so the picture would count as lost after ten seconds.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run pytest tests/unit/scorebug/test_watcher.py --no-cov`
Expected: all pass.

- [ ] **Step 5: Write the failing tests for the app**

```python
def test_a_game_forgotten_on_the_main_menu_does_not_come_back(running):
    left = running.watcher.game
    running.watcher.is_closed = True
    running._follow()
    assert running.watcher.game is left
    # What the main menu does, and then the capture breaks off once more.
    vars(running.watcher).update(game=object(), display=None, is_closed=True)
    running._follow()
    assert running.watcher.game is not left


def test_a_window_that_cannot_be_watched_again_keeps_its_game(running, monkeypatch):
    def refuse(*_):
        raise OSError("no capture")

    left = running.watcher.game
    running.watcher.is_closed = True
    monkeypatch.setattr(FakeWatcher, "start", refuse)
    running._follow()
    assert running.games["Game"] is left
```

- [ ] **Step 6: Run them to see the first one fail**

Run: `uv run pytest tests/unit/scorebug/test_app.py --no-cov -k "come_back or watched_again"`
Expected: the first fails, as the game is still in `App.games`. The second passes, and guards the next step.

- [ ] **Step 7: Implement it in `app.py`**

`_find_game` takes the game out of `self.games` when it hands it out, and leaves it there when a window has it already. `_watch` puts it back with `_remember` when the window cannot be watched.

- [ ] **Step 8: Run them to see them pass**

Run: `uv run pytest tests/unit/scorebug/test_app.py --no-cov`
Expected: all pass.

- [ ] **Step 9: Update the docs**

- `docs/design/scorebug.md`, read end to end: in "Stay out of the way", the main menu hides the score and ends the game, known by its label, and the next game starts clean. In "Limits", a game window closed in the middle of a game keeps that game's score until the next score screen.
- `README.md`: the main menu joins the screens it hides on.

- [ ] **Step 10: Run the four checks**

One call each: `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`.
Expected: all green, with coverage above the floor.

- [ ] **Step 11: Commit**

```powershell
git add src/athc/scorebug/video/watcher.py src/athc/scorebug/app.py tests/unit/scorebug/test_watcher.py tests/unit/scorebug/test_app.py docs/design/scorebug.md README.md
git commit -m "scorebug: hide on the main menu and forget the game"
```

## Left for the owner

Quit a real game with the scorebug on top, then start another: no test runs the game itself.
