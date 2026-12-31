# A scorebug on every window: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every window with a game has a scorebug of its own, all at the same time, from one launch.

**Architecture:** A new class `Scorebug` has everything that belongs to one window: watcher, live game, look, score, messages, log tag. `App` keeps a dictionary of them by window handle, finds windows once a second, updates all of them every turn, and hands shortcuts to the one on the active window. How a game is read does not change.

**Tech stack:** Python 3.13, tkinter, ctypes, pytest, ruff, pyright.

**Spec:** `docs/superpowers/specs/2026-12-26-scorebug-every-window-design.md`

## Global constraints

- One process, started once. Not included: stopping a second scorebug from starting.
- `MOST_SEARCHED = 4`, `FOLLOW_EVERY = 15` and `LOOK_EVERY = 1000` stay as they are.
- The settings file keeps its format.
- Log tag, exactly: `[1, process 35988] ` between the level and the text. Lines about the scorebug itself have none. The terminal never shows it.
- All text files: UTF-8, CRLF, final newline.
- Commit messages: one short line of about 60 characters, no trailers, no mention of any AI tool.
- Never run all tests, and nothing as a baseline. In each task run only the tests it names. Task 5 runs all affected tests, ruff and pyright once.
- Expected values in existing tests are authoritative. Only the tests in the table of Task 3 may expect something else than now, and only what the table says. If any other one fails, the code is wrong.

## Review focus

1. An error in one window: the others are still updated in that turn. (Task 4)
2. Two windows of one browser, so one process ID: a shortcut changes only the active one. (Task 3)
3. A window that closes while others show: with real Tk windows the others stay. (Task 2)
4. A capture that breaks off while its window stays open: look and number stay. (Tasks 3 and 4)
5. The same video in two windows: each has a game of its own, and the log tells them apart. (Tasks 3 and 4)

---

### Task 1: The log says which window a line is about

**Files:** modify `src/athc/scorebug/log.py`, `src/athc/scorebug/video/watcher.py`; test `tests/unit/scorebug/test_log.py`, `tests/unit/scorebug/test_watcher.py`

**Produces:**
- `log.about_window(tag: str) -> ContextManager[None]`: every line written inside it, in this thread, has `[tag] `. Nested, the inner one counts; after it the outer one is back.
- `Watcher.tag: str`, an attribute like `Watcher.video`, `""` until somebody sets it.

- [x] **Step 1: Write the failing tests** in `tests/unit/scorebug/test_log.py`:
  - `test_a_line_says_which_window_it_is_about`: inside `about_window("1, process 35988")` the line ends with ` INFO [1, process 35988] Score: Denver 7, Minnesota 0\n`; one written after the block ends with ` INFO Stopped.\n`.
  - `test_the_tag_is_gone_after_an_error`: an exception leaves the block; the next line has no `[`.
  - `test_every_thread_has_its_own_tag`: two threads, each inside its own tag and both waiting on a `threading.Barrier` before they write; each line has its own thread's tag.
  - `test_the_same_trouble_is_logged_for_each_window`: `log_rarely("clock", "x")` at the same time under two tags gives 2 lines, twice under one tag gives 1.
- [x] **Step 2: Write the failing tests** in `tests/unit/scorebug/test_watcher.py`, with `watcher.tag = "3, process 77"` and a log in `tmp_path`:
  - `test_the_search_says_which_window_it_is_for`: `find_and_read` raises, and `_keep_located()` runs until `closed` is set; the log has `[3, process 77] Unexpected`.
  - `test_a_frame_says_which_window_it_is_for`: `take` raises in `_on_frame(frame)`; the same.
- [x] **Step 3: Run them:** `uv run pytest --no-cov tests/unit/scorebug/test_log.py tests/unit/scorebug/test_watcher.py`. Expected: the new ones fail.
- [x] **Step 4: Implement.** In `log.py` a `ContextVar[str]` holds the tag, a filter on the handler puts it on the record, and the format becomes `%(asctime)s %(levelname)s %(window)s%(message)s`. `_told` in `log_rarely` is kept by tag and `about`. In `watcher.py` move the body of `on_frame_arrived`'s `try` into `_on_frame(self, frame: Image) -> None`. Both `_on_frame` and `_keep_located` run inside `about_window(self.tag)`: the capture's thread is not Python's own, so the tag has to be set at every frame.
- [x] **Step 5: Run them again.** Expected: all pass.
- [x] **Step 6: Commit:** `git commit -m "scorebug: the log can say which window a line is about"`

---

### Task 2: Small parts that several scorebugs need

**Files:** modify `src/athc/scorebug/overlay.py`, `src/athc/scorebug/bar_overlay.py`, `src/athc/scorebug/notice.py`, `src/athc/scorebug/windows.py`, `src/athc/scorebug/look.py`; test the test file of each

**Why one parent:** every `tk.Tk()` starts a new Tk, which now and then fails right after another one (see `start_window` in `tests/unit/scorebug/conftest.py`). Scorebugs now open in the middle of a run, so their windows are `tk.Toplevel` windows of the one that `App` has.

**Produces:**
- `Overlay(size: float = 1.0, *, parent: tk.Misc | None = None)`, `BarOverlay(style: str, art: str, size: float = 1.0, *, parent: tk.Misc | None = None)`, `Notice(*, parent: tk.Misc | None = None)`, `open_window(parent: tk.Misc | None = None)`. Without a parent each is a `tk.Tk()`, as now. `root` is `tk.Tk | tk.Toplevel`.
- `close() -> None` on all three: destroys the window.
- `windows.is_active(handle: int) -> bool`: this very window is the foreground one. `is_in_front` stays as it is.
- `area(display: Display, window: Rect, picture: Picture, cut_at: float | None = None) -> Rect` on `Overlay` and `BarOverlay`: the whole rectangle that `show` takes on the screen, with what a bar has above itself and without what `cut_at` cuts off. `show` uses it.
- `windows.is_clear(handle: int, area: Rect) -> bool`: no other window lies on the four corner pixels or the middle of the area. A point outside the window's own `get_rect` counts at the nearest place inside it: a bar as wide as the game reaches about 2 pixels past the game's window. A point where Windows has no window at all, off the screen, is not covered. `is_uncovered` stays as it is.
- `Look.copy() -> Look`: the same look with dictionaries of its own, and `hidden` False.

- [x] **Step 1: Write the failing tests:**
  - `tests/unit/scorebug/test_overlay.py`, `test_closing_one_leaves_the_others`: a `tk.Tk()` from `start_window`, and under it two `Overlay`, one `BarOverlay` and one `Notice`, all shown. Close the first `Overlay`: `windows.is_open` is False for its handle and True for the other three, and the second `Overlay` can still show another score.
  - `tests/unit/scorebug/test_bar_overlay.py`, `test_windows_takes_a_bar_with_a_parent`: a `BarOverlay` with a parent is painted: `_place` is not None after `show`.
  - `tests/unit/scorebug/test_windows.py`, `test_only_the_very_window_is_active`: as `test_a_window_is_in_front_together_with_its_program`, but the program's other window gives False.
  - `tests/unit/scorebug/test_windows.py`, with a stand-in for `WindowFromPoint` that has another window on a given rectangle: `test_covered_at_a_corner_or_in_the_middle` (each of the five: False; right up to a corner pixel but not on it: True; on an edge between two corners only: True), `test_a_corner_outside_the_window_counts_at_its_edge` (an area 2 pixels wider on both sides than the window: True) and `test_a_corner_off_the_screen_is_not_covered`.
  - `tests/unit/scorebug/test_overlay.py` and `tests/unit/scorebug/test_bar_overlay.py`, `test_tells_the_rectangle_it_takes`: `area` is where the window is after `show`, also with `cut_at`, at the top, and for FOX with a two-point play above the bar.
  - `tests/unit/scorebug/test_look.py`, `test_a_copy_goes_its_own_way`: a copy equals the original; `zoom`, `center_on` and `switch_edge` on the copy leave the original as it was; the copy of a hidden look is not hidden.
- [x] **Step 2: Run them:** `uv run pytest --no-cov tests/unit/scorebug/test_overlay.py tests/unit/scorebug/test_bar_overlay.py tests/unit/scorebug/test_notice.py tests/unit/scorebug/test_windows.py tests/unit/scorebug/test_look.py`. Expected: the new ones fail.
- [x] **Step 3: Implement** as under Produces.
- [x] **Step 4: Run them again.** Expected: all pass.
- [x] **Step 5: Commit:** `git commit -m "scorebug: score windows can share a parent and be closed"`

---

### Task 3: A scorebug for each window

**Files:** create `src/athc/scorebug/scorebug.py`; modify `src/athc/scorebug/app.py`; test `tests/unit/scorebug/test_app.py`

**Consumes:** everything Tasks 1 and 2 produce.

**Produces** in `scorebug/scorebug.py`, moved from `app.py` with what they need (`Source`, `find_week`, `is_leagues_turn`, `NOTICE_FOR`, `AT_SNAP`, `FIELD_CLOCKS`, `NO_FIELD_CLOCKS`, `VISIBILITY`, `PROBLEM_FOR`, `TURN`):

```python
class Games(Protocol):
    """Keeps the games of videos that left their window."""

    def find_game(self, video: str) -> GameReader | None: ...
    def remember(self, video: str, game: GameReader) -> None: ...


class Scorebug:
    """The scorebug of one window: what tells the score, its look and its messages."""

    def __init__(
        self, handle: int, number: int, look: Look, games: Games, parent: tk.Misc
    ) -> None: ...

    # handle, look, watcher: Watcher | None, live: LiveGame | None
    # text, bar, overlay, notice, news, news_until, percent: as in App now
    # tag: "<number>, process <windows.get_process(handle)>"
    # waits: bool = False, True while too many other windows are searched
    has_game: bool  # property
    is_active: bool  # property
    capture_broke_off: bool  # property

    def watch(self) -> None: ...  # start capturing; raises if refused
    def let_go_of_capture(self) -> None: ...
    def update(self, now: float) -> None: ...
    def obey(self, actions: list[str], now: float) -> None: ...
    def close(self) -> None: ...
```

- `has_game`: the source has a picture and is not `lost`; for a live game also `live.started`. A hidden look does not matter.
- `is_active`: `has_game`, and `windows.is_in_front(handle)` for a live game or `windows.is_active(handle)` for everything else.
- `capture_broke_off`: there is a watcher and its `closed` is set.
- `watch()`: a new `Watcher` with `tag` and `video`, and the game from `games.find_game`. The first time it also makes the `LiveGame`, if the video is `GAME` and `is_live(handle)`. If starting fails, the game goes back to `games` and the error goes on.
- `let_go_of_capture()`: stops the watcher and sets it to None. Its game goes to `games`, but never that of a live game. The live game, look and number stay.
- `update(now)`: what `App._follow` does now after `_look_around`, for this one window. The watcher's `paused` is `video is None or waits or live is not None`. Without a source, a video or a place on the screen the score hides. With a display it also hides, message included, unless `windows.is_clear(handle, overlay.area(...))`; without one the message goes by `is_uncovered` at `overlay.middle`, as now.
- `close()`: `let_go_of_capture()`, then closes the live game and the score's windows.
- It never asks for the time itself; `now` comes from `App`. `told` and `problem` only hold texts, as they are about one window.

`App` keeps `look` (the one changed last), `shortcuts`, `refused`, `look_at`, `games`, `errors`, `unsaved`, and gets:
- `root: tk.Tk` from a module function `open_root() -> tk.Tk`, hidden. It runs the main loop, and every scorebug has it as parent.
- `scorebugs: dict[int, Scorebug]`, and `count: int` for the numbers.
- `find_game` and `remember`, public now, so that `App` is a `Games`. `find_game` still never hands out a game that a window has.
- `_find_active() -> Scorebug | None`.

`handle`, `watcher`, `watchers`, `lives`, `text`, `bar`, `overlay` and `notice` go away.

**Shortcuts:** `_obey_shortcuts` always takes what was pressed. With an active scorebug it calls `obey`. If that changed the look (`Look.is_like`), then `self.look = active.look.copy()`, then it saves (decided after the review). Without one it changes and saves nothing. A new scorebug starts with `self.look.copy()`.

**Turn:** `_follow` looks around if there is no scorebug, a window closed, a capture broke off, or `look_at` is due. Then it updates every scorebug. It returns whether there is one.

**Looking around:**

```python
for handle, each in list(self.scorebugs.items()):
    if not windows.is_open(handle):
        each.close()
        del self.scorebugs[handle]
    elif each.capture_broke_off:
        each.let_go_of_capture()
searched = 0
for handle in find_sources():
    if handle in self.refused:
        continue
    each = self.scorebugs.get(handle)
    # The game itself is not searched for.
    if each is None:
        is_searched = not (whats_on(handle) == GAME and is_live(handle))
    else:
        is_searched = not each.has_game and each.live is None
    if is_searched and searched == MOST_SEARCHED:
        if each is not None:
            each.waits = True
        continue
    searched += is_searched
    # Make a new one if needed, watch() if it has no watcher, waits = False. If Windows
    # refuses, log it as now, close it, and add the handle to refused.
```

- [x] **Step 1: Change the stand-ins** in `tests/unit/scorebug/test_app.py`, with no other expectation:
  - The fixtures patch `Overlay`, `BarOverlay`, `Notice`, `Watcher`, `LiveGame` in `athc.scorebug.scorebug`, `is_live` in both modules, and `app.open_root` with `SimpleNamespace`. `desktop` also patches `windows.is_clear` (`desktop.uncovered`), `windows.is_active` (`handle == desktop.front`) and `windows.get_process` (always 35988). `play_clip` patches `Watcher` there too. Names that moved, such as `NOTICE_FOR` and `find_week`, are taken from `athc.scorebug.scorebug`.
  - `FakeOverlay` and `FakeNotice` take `parent=None` and get `close()`, which sets `visible` to False. `FakeOverlay` gets `area()`.
  - A helper `one(running, handle=1) -> Scorebug` returns `running.scorebugs[handle]`.
  - In all tests `running.overlay`, `.look`, `.watcher`, `.notice`, `.text`, `.bar` become `one(running).…`, `.watchers[n]` becomes `one(running, n).watcher`, `.lives[n]` becomes `one(running, n).live`, and `.overlay.root` becomes `.root`. The same for `playing` and `broken`. A test whose window closes takes `one(running)` before that.
  - `test_style_and_art_pick_the_overlay` calls `_follow()` before it looks.
- [x] **Step 2: Change the tests about several windows,** and only these:

| Test now | What it expects from now on |
| :--- | :--- |
| `test_follows_to_the_game_used_last` | `test_every_window_has_its_own`: both show, neither watcher rests, and it stays so when the other window comes to the front |
| `test_stays_while_the_window_used_last_has_no_game` | The one without a game does not show, the other does; both are read; with its picture back both show |
| `test_finds_the_game_behind_other_windows` | Only window 1 shows; all three are read |
| `test_searches_only_a_few_windows_at_once` | Still 4 scorebugs of 6 windows. New beside it: with 4 windows searched, a window that has a game and a live game are still added; one that loses its game while 4 others are searched rests until one of them closes |
| `test_looks_for_another_window_only_once_a_second` | Window 2 has none before the next look around, and one after it |
| `test_lets_go_of_windows_that_close` | Window 1's watcher is stopped and its overlay closed; window 2 still shows |
| `test_every_window_gets_the_choice` | `test_only_the_active_window_gets_the_choice`: window 1 in front, so only it goes to False; window 3, opened later, starts with False; window 2 stays True |
| `test_goes_on_with_another_game_when_its_window_closes` | Window 2 still shows; with none left, `_follow()` is False and both overlays are closed |
| `test_goes_on_without_a_window_that_cannot_be_watched` | `list(scorebugs) == [1]`, `tried == [2, 1]` |
| `test_two_windows_never_share_a_game` | The same, without the line about `handle` |
| `test_tells_it_to_a_game_that_is_not_the_one_shown` | The same two answers of `in_front`, without the lines about `handle` |
| `test_a_live_game_and_a_video` | Both show at the same time, each with its own points; the live game's watcher rests, the video's does not |
| `test_goes_to_a_live_game_whose_picture_was_never_found` | The live game shows though its watcher has no picture |
| `test_a_game_in_its_menu_leaves_the_score_to_a_video` | Not started: it does not show and a shortcut changes nothing, also in the file; started: it shows |
| `test_every_live_game_looks_at_every_turn` | The same, without the line about `handle` |
| `test_says_it_on_the_way_back_from_a_video` | The video's window never says it; the game's says it again when the user is back after its 5 seconds |
| `test_the_field_clocks_shortcut_goes_by_the_window_shown` | It goes by the active window: `desktop.front` instead of the order of windows |
| `test_a_capture_that_breaks_off_behind_a_video` | It is captured again in the same turn, and the live game is the same one |
| `test_a_live_window_that_closes_after_its_capture` | The live game is closed once, when the window closes, and its scorebug is gone |

- [x] **Step 3: Add the new failing tests:**
  - `test_a_shortcut_changes_only_the_active_window`: two windows with the same process; window 2 in front; `NEXT_STYLE` and `SMALLER`: window 2 is `cbs`, window 1 still `basic` at 100, and the file has window 2's look.
  - `test_a_shortcut_does_nothing_without_an_active_window`: `front = 99`; `NEXT_STYLE`: nothing changes, there is no settings file, and the press does not count later either.
  - `test_a_shortcut_does_nothing_on_a_window_without_a_game`, for `picture=None` and `lost=True`.
  - `test_a_hidden_scorebug_comes_back_only_in_its_window`: hidden with `NEXT_STYLE` after the last style in window 1: window 2 still shows, a new window 3 shows, and `NEXT_STYLE` in window 1 brings it back.
  - `test_a_new_window_starts_with_the_look_changed_last`: change window 2, then window 1, then open window 3: it has window 1's look, and changing it leaves window 1 as it was.
  - `test_another_video_keeps_the_look_of_its_window`.
  - `test_a_capture_that_breaks_off_keeps_the_look`: the same `Scorebug` object goes on with a new watcher.
  - `test_only_the_window_out_of_sight_hides`, for covered, minimized and another tab, with `rect` and `uncovered` by window.
  - `test_two_live_games_show_their_own_scores`.
  - `test_any_mix_of_live_games_and_videos`, for 2 and 0, 0 and 2, 1 and 1, 2 and 2, 3 and 1, 1 and 3, each window with its own teams and points: every window shows its own score, a shortcut changes only the active window's scorebug, on a game and on a video, and closing one leaves all the others showing.
  - `test_goes_by_the_rectangle_of_the_score_shown`: `is_clear` is asked with what `area` gives for the display that would show, `cut_at` included; False hides score and message, True brings both back.
  - `test_another_active_window_hides_nothing`: `front = 99` and nothing covered: both scorebugs stay.
- [x] **Step 4: Run it:** `uv run pytest --no-cov tests/unit/scorebug/test_app.py`. Expected: it fails, as `athc.scorebug.scorebug` does not exist.
- [x] **Step 5: Implement** as under Produces.
- [x] **Step 6: Run it again.** Expected: all pass.
- [x] **Step 7: Commit:** `git commit -m "scorebug: every window with a game has its own scorebug"`

---

### Task 4: Log lines and errors by window

**Files:** modify `src/athc/scorebug/app.py`, `src/athc/scorebug/scorebug.py`; test `tests/unit/scorebug/test_app.py`

**Consumes:** `log.about_window`, `Scorebug.tag`.

- `App` runs `watch`, `update`, `obey` and `close` of a scorebug inside `about_window(each.tag)`.
- A window that closes logs `Closed.`, but only if its game was logged with `Watching:` before. The end of the scorebug logs only `Stopped.`
- An error in one scorebug's `update` is told as now, inside its tag and once for each window, and the others are still updated in that turn. `_follow` then returns False, so the next turn is in 1 second, as the message says.

- [x] **Step 1: Write the failing tests:**
  - `test_the_log_tells_the_windows_apart`: two windows with the same video, both process 35988: the log has `[1, process 35988] Watching: Game` and `[2, process 35988] Watching: Game`, and each `Score:` line has the tag of its window.
  - `test_the_log_says_when_a_window_closes`: `[1, process 35988] Closed.` once; a YouTube window without a game that closes adds no line; `Started.` and `Stopped.` have no tag.
  - `test_a_window_opened_later_gets_a_new_number`: close window 1, open it again: `[2, process 35988]`.
  - `test_a_capture_that_breaks_off_keeps_the_number`.
  - `test_an_error_in_one_window_leaves_the_others`: `get_rect` raises for window 1 only: window 2 shows its new score after the same turn, `WARN` is told once over three turns, the log line has window 1's tag, and the next turn is planned `LOOK_EVERY` later.
  - `test_the_same_error_in_two_windows_is_logged_for_both`.
- [x] **Step 2: Run it:** `uv run pytest --no-cov tests/unit/scorebug/test_app.py`. Expected: the new ones fail.
- [x] **Step 3: Implement.**
- [x] **Step 4: Run it again.** Expected: all pass.
- [x] **Step 5: Commit:** `git commit -m "scorebug: log lines and errors are told by window"`

---

### Task 5: Docs, cost and the last checks

**Files:** modify `README.md`, `docs/usage/scorebug.txt`, `docs/design/scorebug.md`, `TODO.md`, the spec's Known limits

- [x] **Step 1: README.md and docs/usage/scorebug.txt:** shortcuts change the scorebug of the window in front, and do nothing if it has none; every window with a game has its own, and a new one starts with the look changed last; it hides while another window lies on one of its corners or its middle; the log's number and process ID, with one line as an example.
- [x] **Step 2: docs/design/scorebug.md:** step 1 (all windows are followed, at most four without a game are searched), step 8 (shortcuts, look and settings file by window), step 9 (what counts as covered), and a short part on the code: `app.py` finds windows, `scorebug.py` is one window's scorebug.
- [x] **Step 3: docs/design/scorebug.md:** a game in its menu shows nothing and takes no shortcuts; `scorebug.py` shows a `Source`; the drawing says "for every window".
- [x] **Step 4: TODO.md:** tick the entry and correct it to: `- [x] A scorebug on every window with a game at once, such as a live game and one on YouTube; shortcuts change only the active window's`
- [x] **Step 5: Measure what reading costs:** a script in the scratchpad hands the frames of the clip `time_out` to `Watcher.take` and prints the average milliseconds a frame. Write it, with what it means for one, two and four videos at 30 frames a second, in docs/design/scorebug.md and in place of the spec's line about the processor.
- [x] **Step 6: Run each once, after the last edit, review fixes included:**

```powershell
uv run pytest --no-cov tests/unit/scorebug/test_app.py tests/unit/scorebug/test_log.py tests/unit/scorebug/test_look.py tests/unit/scorebug/test_overlay.py tests/unit/scorebug/test_bar_overlay.py tests/unit/scorebug/test_notice.py tests/unit/scorebug/test_watcher.py tests/unit/scorebug/test_windows.py tests/unit/scorebug/test_capture.py
```

```powershell
uv run ruff check .
```

```powershell
uv run ruff format .
```

```powershell
uv run pyright
```

- [x] **Step 7: Commit:** `git commit -m "Docs: a scorebug on every window"`

**By hand, for the user after the hand-off:** two YouTube windows side by side, and the game beside a video. No test covers real windows with real games in them.
