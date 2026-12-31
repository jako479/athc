# One Window for the Score Bug Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The score bug and its notices are drawn in one see-through window per watched window, which stays on the screen, follows by what Windows reports, and knows two places: on the picture and under it.

**Architecture:** A new `Sheet` owns the one Tk window and a kept picture of it; `Overlay`, `BarOverlay` and `Notice` keep their names and methods but draw a picture into the sheet instead of owning a window. A new `WindowEvents` thread tells where each watched window is and moves the sheet with it. The game itself gets no capture any more.

**Tech Stack:** Python 3.13, Tk, ctypes on user32/gdi32, numpy, Pillow, pytest. No new dependency.

**Spec:** `docs/superpowers/specs/2026-12-30-scorebug-one-window-design.md`. Findings on OBS: `docs/design/TODO/scorebug-obs-support.md`.

## Global Constraints

- The code and its tests are changed in place: no second set of either.
- The score bug looks the same on the screen. Only the letters of the plain text style and of the notices may differ by a hair.
- The looks that the tests expect stay: fonts, colors, sizes, places. The tests of the place above the picture go away. Any other expected value that has to change is listed in the final report, with the old and the new value and the reason.
- The window's title is exactly `Scorebug`. The notice is exactly `Not enough room for the score bug`.
- The window lets every click through, never takes the focus, and is not marked as a tool window.
- A screen of exactly 640 x 480 counts as the small one.
- In docs: "score bug" for the thing on the screen, "scorebug" for the program.
- Text files are UTF-8 with CRLF and a final newline.
- `AGENTS.md` holds for everything else: per task run only the tests of the code just changed; never `uv run pytest` alone; no baseline runs; commit messages are one line of about 60 characters, without any mention of AI tools and without trailers; no commit to main, no merge.

## Review Focus

1. **A second screen with another scaling.** The window and what is drawn in it stay in real pixels and line up with the picture. Test in Task 5.
2. **The watched window is minimized and restored.** The sheet stays, is painted empty, and shows again at the right place. Test in Task 9.
3. **Two watched windows at once.** Each sheet follows its own window only. Test in Task 9.
4. **A watched window closes while an event about it is on its way.** No error, nothing is moved. Test in Task 9.
5. **The style changes between plain text and a network style during a fade.** Nothing of the old style is left in the window. Test in Task 8.

---

## Files

| File | What changes |
| :--- | :--- |
| `src/athc/scorebug/picture.py` | Two places; `find_edge()` without a place |
| `src/athc/scorebug/look.py` | `next_place` goes between two |
| `src/athc/scorebug/bars.py`, `changes.py` | What only the place above used goes |
| `src/athc/scorebug/windows.py` | Screens together, the screen of a point, `Surface`, `move`; `paint` goes |
| `src/athc/scorebug/live/game.py` | Picture never smaller than real size; `beside_allowed` |
| `src/athc/scorebug/sheet.py` | New: `Sheet`, `find_area` |
| `src/athc/scorebug/letters.py` | New: text drawn with Pillow for the plain text style and the notices |
| `src/athc/scorebug/overlay.py`, `bar_overlay.py`, `notice.py` | Draw into the sheet |
| `src/athc/scorebug/window_events.py` | New: `WindowEvents` |
| `src/athc/scorebug/scorebug.py`, `app.py` | Places, the key, the sheet, the events, no capture for the game |
| `tests/unit/scorebug/` | Changed in place; new `test_sheet.py`, `test_letters.py`, `test_window_events.py` |
| `docs/design/`, `README.md`, `docs/usage/scorebug.txt`, `TODO.md` | Task 10 |

---

### Task 1: Two places

**Files:**
- Modify: `src/athc/scorebug/picture.py`, `look.py`, `bars.py`, `changes.py`, `overlay.py`, `bar_overlay.py`, `scorebug.py`
- Test: `tests/unit/scorebug/test_look.py`, `test_bar_overlay.py`, `test_overlay.py`, `test_app.py`, `test_chrome_app.py`, and any other test that names `ABOVE`

**Interfaces:**
- Produces: `picture.PLACES == (ON, UNDER)`; no `picture.ABOVE`; `Picture.find_edge(self) -> float`, the row where the picture ends; `Overlay.needs(self, window: Rect, picture: Picture) -> Rect` and the same on `BarOverlay`, both for under the picture; `Look.next_place()` goes between `ON` and `UNDER`.
- The words in the settings file stay: `ON == "bottom"`, `UNDER == "under"`.

- [ ] **Step 1: Change the tests.** Delete the tests and the parameters of the place above. Add to `tests/unit/scorebug/test_look.py`:

```python
def test_a_saved_place_above_counts_as_on_the_picture(tmp_path):
    file = tmp_path / "scorebug.toml"
    save_last_used(file, {"edge": "top"})
    assert load_look(file).edge == ON


def test_the_place_goes_between_on_and_under():
    look = Look()
    look.next_place()
    assert look.edge == UNDER
    look.next_place()
    assert look.edge == ON
```

- [ ] **Step 2: Run them; they fail.** `uv run pytest --no-cov tests/unit/scorebug/test_look.py`
- [ ] **Step 3: Remove the place above** from the files above: `ABOVE`, the `ABOVE` branches of `needs`, `_find_place`, `body_area` and `find_edge`, `bars.last_row_above` and what only it uses, and the `edge` parameter of `needs`. `load_look` already gives the usual place for a word it does not know.
- [ ] **Step 4: Run the tests of the files changed; they pass.**
- [ ] **Step 5: Commit.** `scorebug: two places, on the picture and under it`

### Task 2: Room, the key and its notice

**Files:**
- Modify: `src/athc/scorebug/windows.py`, `live/game.py`, `scorebug.py`
- Test: `tests/unit/scorebug/test_windows.py`, `test_live_game.py`, `test_app.py`

**Interfaces:**
- Produces in `windows.py`: `list_work_areas() -> list[Rect]`, every screen without its taskbar; `is_on_screens(area: Rect) -> bool`, whether all of the area lies on them together; `get_screen(x: int, y: int) -> Rect | None`, the whole screen with this point, or the nearest.
- Produces in `live/game.py`: `SMALL_SCREEN = (640, 480)`; `LiveGame.beside_allowed: bool`, False while the game's drawing area fills its screen or its screen is the small one; set at every `look`.
- Produces in `scorebug.py`: `NO_ROOM = "Not enough room for the score bug"` in place of the dict.

- [ ] **Step 1: Write the failing tests.**

```python
# tests/unit/scorebug/test_windows.py
SCREENS = [Rect(0, 0, 1920, 1040), Rect(1920, 0, 1920, 1040)]


@pytest.mark.parametrize(
    ("area", "expected"),
    [
        (Rect(100, 1000, 646, 40), True),  # ends on the taskbar's edge
        (Rect(100, 1000, 646, 41), False),
        (Rect(0, 500, 10, 10), True),
        (Rect(-1, 500, 10, 10), False),
        (Rect(3830, 0, 10, 10), True),
        (Rect(3831, 0, 10, 10), False),
        (Rect(5, 0, 10, 10), True),
        (Rect(5, -1, 10, 10), False),
        (Rect(1900, 100, 40, 40), True),  # across both screens
    ],
)
def test_room_is_all_of_it_on_the_screens_together(monkeypatch, area, expected):
    monkeypatch.setattr(windows, "list_work_areas", lambda: SCREENS)
    assert windows.is_on_screens(area) is expected


def test_without_a_screen_nothing_is_on_one(monkeypatch):
    monkeypatch.setattr(windows, "list_work_areas", lambda: [])
    assert not windows.is_on_screens(Rect(0, 0, 10, 10))
```

```python
# tests/unit/scorebug/test_live_game.py
@pytest.mark.parametrize(
    ("height", "scale"),
    [
        (480, SCALE),
        (479, SCALE),
        (457, SCALE),
        (481, SCALE * 481 / 480),
        (960, SCALE * 2),
    ],
)
def test_the_picture_is_never_smaller_than_its_real_size(height, scale):
    picture = find_place(Rect(0, 0, 646, 509), Rect(3, 26, 640, height))
    assert picture.scale == pytest.approx(scale)
```

  And for `beside_allowed`, with `windows.get_client` and `windows.get_screen` replaced: drawing area equal to its screen gives False; a screen of 640 x 480 gives False, also with a drawing area of 640 x 457; screens of 641 x 480 and of 640 x 481 give True; 640 x 480 on 1920 x 1080 gives True.

  In `tests/unit/scorebug/test_app.py`, in place of the tests of the old notices:
  - `test_the_key_goes_under_the_picture_with_room_there`: `look.edge == UNDER`, no notice.
  - `test_the_key_goes_back_onto_the_picture`: from under, `look.edge == ON`.
  - `test_without_room_the_key_changes_nothing_and_says_so`: `look.edge` stays `ON`, the notice is `NO_ROOM`.
  - `test_a_choice_under_stays_while_there_is_no_room`: `look.edge == UNDER`, shown `ON`; after the key still `UNDER`, the notice is `NO_ROOM`; with room again it shows under.
  - `test_the_game_in_full_screen_is_on_the_picture_and_the_key_says_so`.
  - `test_a_video_in_full_screen_keeps_its_room_under_the_picture`.
  - `test_room_counts_on_every_side`: `needs` one pixel off the screens at each of the four sides gives `ON`, on the edge gives `UNDER`.

- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement.**
  - `find_place`: `larger = max(client.height / CLIENT_HEIGHT, 1.0)`.
  - `Scorebug._pick_place(window, picture)`: `ON` if `look.edge == ON`, or if `self.live` is there and not `beside_allowed`, or if not `windows.is_on_screens(self.overlay.needs(window, picture))`; else `UNDER`.
  - `keys.POSITION` in `obey`: without a window or a picture, `look.next_place()`. Shown under: `look.edge = ON`. Shown on the picture: `look.edge = UNDER` if `_pick_place` would give `UNDER` for it, else `_say(NO_ROOM, now)` and the look stays.
  - `_say_no_room` goes.
- [ ] **Step 4: Run the tests of the three files; they pass.**
- [ ] **Step 5: Commit.** `scorebug: room on all screens, and the key says no room`

### Task 3: The game without a capture

**Files:**
- Modify: `src/athc/scorebug/scorebug.py` (`watch`), `src/athc/scorebug/app.py` (`_watch`)
- Test: `tests/unit/scorebug/test_app.py`

**Interfaces:**
- Produces: for the game itself (`whats_on(handle) == GAME and is_live(handle)`), `Scorebug.watch()` makes `self.live` and no watcher, and never raises for a capture. `App._watch` returns early when `each.watcher` or `each.live` is there.

- [ ] **Step 1: Write the failing tests** in `tests/unit/scorebug/test_app.py`: `test_the_game_itself_is_not_captured` (no `Watcher` is started, `scorebug.live` is set, `scorebug.watcher is None`); `test_a_refused_capture_cannot_take_the_games_score_bug_away` (the capture stand-in raises for every window; the game's handle is not in `app.refused` and has its scorebug); `test_a_video_is_captured_as_before`. Change the tests that expect a watcher for the game, and list each in the final report.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `tests/unit/scorebug/test_app.py` and `tests/unit/scorebug/test_live_game.py`; they pass.**
- [ ] **Step 5: Commit.** `scorebug: no capture of the game's own window`

### Task 4: A kept picture of a window

**Files:**
- Modify: `src/athc/scorebug/windows.py`
- Test: `tests/unit/scorebug/test_windows.py`

**Interfaces:**
- Produces:

```python
class Surface:
    """The picture of a see-through window, kept between two paints."""

    def __init__(self, width: int, height: int) -> None: ...

    pixels: (
        np.ndarray
    )  # height x width x 4: blue, green, red, alpha; colors times alpha

    def show(
        self, handle: int, left: int, top: int, changed: Rect | None = None
    ) -> bool:
        """Hand it to Windows at this place on the screen; with `changed`, only that part."""

    def close(self) -> None: ...


def move(handle: int, left: int, top: int) -> None:
    """Move a window without changing its size, its order or the focus."""
```

- `Surface` keeps one `CreateDIBSection` for its life, and `pixels` is a numpy view of its memory. `show` calls `UpdateLayeredWindowIndirect` with `ULW_ALPHA`, a whole-window alpha of 255, and `prcDirty` set to `changed`. `move` calls `SetWindowPos` with `SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS`.

- [ ] **Step 1: Write the failing tests:** `test_a_surface_hands_over_only_the_changed_part` (stand-in for `UpdateLayeredWindowIndirect`: the dirty rectangle equals `changed`, and is absent without it); `test_a_surface_keeps_its_picture_between_two_paints` (the same memory address at both calls); `test_a_real_window_takes_a_surface` (a real Tk window made as in `test_windows_takes_a_see_through_bar`: `show` returns True); `test_moving_leaves_size_order_and_focus_alone` (stand-in for `SetWindowPos`: the flags).
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `tests/unit/scorebug/test_windows.py`; it passes.**
- [ ] **Step 5: Commit.** `scorebug: a kept picture for a see-through window`

### Task 5: The sheet

**Files:**
- Create: `src/athc/scorebug/sheet.py`, `tests/unit/scorebug/test_sheet.py`
- Modify: `src/athc/scorebug/scorebug.py`, `tests/unit/scorebug/conftest.py`, `tests/unit/scorebug/test_app.py`

**Interfaces:**
- Consumes: `windows.Surface`, `windows.move`, `windows.let_clicks_through`.
- Produces:

```python
SCORE, NOTICE = "score", "notice"  # drawn in this order, the notice on top
TITLE = "Scorebug"
# In game coordinates: how far the window reaches out of the picture at each side.
ROOM_BESIDE = 0


def find_room_under(scale: float) -> int:
    """How many pixels the tallest style takes under the picture at the largest size."""


def find_area(window: Rect, picture: Picture) -> Rect:
    """Where the sheet is on the screen: the picture, the room at its sides and under it."""


class Sheet:
    """One see-through window over a picture, in which everything is drawn."""

    def __init__(self, parent: tk.Misc | None = None) -> None: ...

    root: tk.Tk | tk.Toplevel
    handle: int
    area: Rect | None  # None until it is first put somewhere

    def put(self, area: Rect) -> None:
        """Be there on the screen. The first time, come onto the screen for good."""

    def draw(
        self,
        layer: str,
        picture: np.ndarray | None,
        left: int = 0,
        top: int = 0,
        opacity: float = 1.0,
    ) -> None:
        """Have this layer show the picture at this place on the screen; None for nothing."""

    def paint(self) -> None:
        """Hand Windows what changed since the last time, if anything did."""

    def close(self) -> None: ...
```

- `find_area`: left `round(window.left + picture.left - ROOM_BESIDE * scale)`, top `round(window.top + picture.top)`, width `round((GAME_WIDTH + 2 * ROOM_BESIDE) * scale)`, height `round(picture.end * scale) + find_room_under(scale)`.
- The window is made as `overlay.open_window` makes one, without the see-through color, with `root.title(TITLE)`. It is never withdrawn.
- A layer's place is kept against the sheet's own corner. `put` with a new place and the same size only calls `windows.move`. `put` with a new size makes a new `Surface` and paints everything again.
- `paint` lays the layers into `Surface.pixels` in the order above, each with its own opacity, and calls `Surface.show` with the smallest rectangle that holds every change, cut to the sheet. It calls nothing when no layer changed. A layer changed if its picture, its place against the sheet or its opacity is another one; the same picture object, or one with equal pixels, is no change.
- `Scorebug` makes `self.sheet = Sheet(parent)` in `__init__`, calls `self.sheet.put(find_area(rect, picture))` in `update` whenever both are known, `self.sheet.paint()` at the end of every `update` whichever way it ends, and `self.sheet.close()` in `close`. `windows.keep_above` is called for `self.sheet.handle`.

- [ ] **Step 1: Write the failing tests** in `tests/unit/scorebug/test_sheet.py`, with a `sheet` fixture in `conftest.py` built like `overlay`:
  - `test_it_is_called_scorebug_and_can_be_recorded`: `windows.get_title(sheet.handle) == "Scorebug"`; no `WS_EX_TOOLWINDOW`; `WS_EX_TRANSPARENT`, `WS_EX_LAYERED` and `WS_EX_NOACTIVATE` are set.
  - `test_it_comes_onto_the_screen_when_first_put_and_stays`: not visible before `put`; visible after; still visible after every layer was drawn as None and painted.
  - `test_only_what_changed_goes_to_windows`: with a stand-in for `Surface.show`, a picture of 40 x 10 drawn at 30, 20 inside the sheet gives exactly that rectangle; a second `paint` without a change calls nothing; an equal picture in a new array calls nothing.
  - `test_a_layer_that_goes_leaves_nothing_behind`: after `draw(SCORE, None)` the alpha of its old rectangle in `Surface.pixels` is 0, and the rectangle handed over is the old one.
  - `test_the_notice_lies_over_the_score`, `test_each_layer_fades_alone` (score at 0.5, notice at 1.0: alpha about 128 and 255).
  - `test_moving_does_not_paint`: `put` at another place with the same size calls `windows.move` and no `Surface.show`, and a layer drawn at its place moved by the same amount is no change.
  - `test_a_new_size_paints_everything_again`.
  - `test_what_reaches_out_of_the_sheet_is_cut`.
  - `test_the_sheet_holds_every_style_under_the_picture`: for every style of `look.STYLES` at size `MOST`, with `Picture(100, 100, 1.25)` and with `Picture(-3, -22, 1.04865, 478.4)`, the rectangle of `area(...)` under the picture lies inside `find_area(...)`; for the plain text with the two longest team names of `athc.scorebug.teams`. Raise `ROOM_BESIDE` to the smallest whole number that makes this pass, and keep 0 if it passes.
  - `test_real_pixels_on_a_screen_with_another_scaling` (Review Focus 1): `find_area` and a layer's place use the pixels they are given, with `windows.use_real_pixels()` in force, at a place on a second screen such as `Rect(2500, 300, 808, 636)`.
  - In `tests/unit/scorebug/test_app.py`: a stand-in for `scorebug.Sheet` beside the three that are there; `test_the_sheet_is_painted_at_every_update`; `test_the_sheet_stays_while_the_score_bug_hides`.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement `sheet.py` and the calls in `scorebug.py`.** The three old windows still draw as before.
- [ ] **Step 4: Run `tests/unit/scorebug/test_sheet.py` and `tests/unit/scorebug/test_app.py`; they pass.**
- [ ] **Step 5: Commit.** `scorebug: one see-through window over the picture`

### Task 6: The network styles in the sheet

**Files:**
- Modify: `src/athc/scorebug/bar_overlay.py`, `scorebug.py`, `tests/unit/scorebug/test_bar_overlay.py`, `tests/unit/scorebug/conftest.py`

**Interfaces:**
- Consumes: `Sheet.draw(SCORE, ...)`.
- Produces: `BarOverlay(style: str, art: str, size: float = 1.0, *, sheet: Sheet)`; `handle` is the sheet's; `show` ends in `sheet.draw(SCORE, bar[:, :width], left, top, opacity)`; `hide` in `sheet.draw(SCORE, None)`; `close` only shuts its worker down. `visible` means that it is drawn. No `root` of its own.

- [ ] **Step 1: Change the tests.** The `painted` fixture stands in for `Sheet.draw` and keeps picture, left and top as before; a test that read the window's rectangle reads the last draw instead, with the same expected numbers. Add `test_hiding_draws_nothing_and_keeps_the_window`.
- [ ] **Step 2: Run `tests/unit/scorebug/test_bar_overlay.py`; it fails.**
- [ ] **Step 3: Implement,** and pass `sheet=self.sheet` in `Scorebug._pick_overlay`.
- [ ] **Step 4: Run `tests/unit/scorebug/test_bar_overlay.py` and `tests/unit/scorebug/test_app.py`; they pass.**
- [ ] **Step 5: Commit.** `scorebug: the network styles are drawn in the one window`

### Task 7: The plain text style and the notices in the sheet

**Files:**
- Create: `src/athc/scorebug/letters.py`, `tests/unit/scorebug/test_letters.py`
- Modify: `src/athc/scorebug/overlay.py`, `notice.py`, `scorebug.py`, `tests/unit/scorebug/test_overlay.py`, `tests/unit/scorebug/test_notice.py`, `tests/unit/scorebug/conftest.py`

**Interfaces:**
- Produces in `letters.py`:

```python
SEMIBOLD, BOLD, ARIAL = (
    "seguisb.ttf",
    "segoeuib.ttf",
    "arial.ttf",
)  # in C:/Windows/Fonts


@dataclass(frozen=True)
class Letters:
    """One text, with the middle of its left end at x, y in the picture's pixels."""

    text: str
    x: int
    y: int
    color: str
    font: str
    size: int  # the font's size in pixels, as Tk's negative sizes are
    edge: int  # how thick its black edge is


def measure(font: str, size: int, text: str) -> int: ...


def write(picture: Image.Image, letters: Letters) -> None:
    """Draw the text with its edge: eight black copies around it, then the text itself."""
```

- `Overlay(size: float = 1.0, *, sheet: Sheet)` and `Notice(*, sheet: Sheet)`. Each keeps `drawn: list[Letters]` of the texts it last drew, and draws through `Sheet.draw(SCORE, ...)` or `Sheet.draw(NOTICE, ...)`. The colors, sizes, places and the shapes for the timeouts and the flag are the ones the Tk code has today. `Overlay`'s opacity goes to `Sheet.draw`. `open_window` and the see-through color go.

- [ ] **Step 1: Change the tests.** A test that read Tk canvas items reads `drawn` or the picture given to `Sheet.draw`: the texts, the colors, the fonts by file and the sizes stay the same numbers. A test that read the window's place reads the last draw. `tests/unit/scorebug/test_windows.py` uses the `overlay` fixture only as a real window of ours; it takes the `sheet` fixture instead. Add in `tests/unit/scorebug/test_letters.py`: `test_the_edge_is_black_on_every_side`, `test_a_text_is_as_wide_as_measured`, `test_see_through_where_nothing_is_written`.
- [ ] **Step 2: Run the three test files; they fail.**
- [ ] **Step 3: Implement,** and pass the sheet in `Scorebug._pick_overlay` and where the notice is made.
- [ ] **Step 4: Run `tests/unit/scorebug/test_letters.py`, `test_overlay.py`, `test_notice.py`, `test_app.py`; they pass.**
- [ ] **Step 5: Commit.** `scorebug: the plain text and the notices are drawn in the one window`

### Task 8: Only the sheet is left

**Files:**
- Modify: `src/athc/scorebug/scorebug.py`, `windows.py`, `tests/unit/scorebug/test_app.py`, `tests/unit/scorebug/test_windows.py`, `tests/ai_driven/run_scorebug.py`

**Interfaces:**
- Produces: `windows.paint` is gone, with its tests. `Scorebug.close` closes the three and the sheet. Nothing calls `withdraw` or `deiconify` for a score bug any more.

- [ ] **Step 1: Write the failing tests** in `tests/unit/scorebug/test_app.py`: `test_a_new_style_leaves_nothing_of_the_old_one` (Review Focus 5: from a network style to the plain text in the middle of a fade, the last draw of `SCORE` is the plain text's and the old overlay drew None); `test_a_notice_shows_while_the_score_bug_is_away`; `test_a_covered_score_bug_is_painted_empty`.
- [ ] **Step 2: Run them; they fail or pass by chance.** Fix what fails.
- [ ] **Step 3: Remove `windows.paint`,** and whatever nothing uses any more. Make `tests/ai_driven/run_scorebug.py` read `handle` and `visible` as they are now.
- [ ] **Step 4: Run `tests/unit/scorebug/test_app.py`, `test_chrome_app.py`, `test_windows.py`; they pass.**
- [ ] **Step 5: Commit.** `scorebug: the three windows are gone`

### Task 9: Following by what Windows reports

**Files:**
- Create: `src/athc/scorebug/window_events.py`, `tests/unit/scorebug/test_window_events.py`
- Modify: `src/athc/scorebug/sheet.py`, `scorebug.py`, `app.py`, `tests/unit/scorebug/test_sheet.py`, `tests/unit/scorebug/test_app.py`

**Interfaces:**
- Produces:

```python
class WindowEvents:
    """Knows where the watched windows are, by what Windows reports, on its own thread."""

    def start(self) -> None: ...
    def stop(self) -> None: ...
    def follow(self, handle: int) -> None: ...
    def forget(self, handle: int) -> None: ...

    def attach(self, handle: int, ours: int, left: int, top: int) -> None:
        """Keep our window this far from the watched one's corner, and move it at once
        whenever that one moves."""

    def find_rect(self, handle: int) -> Rect | None:
        """Where the watched window was last seen; None while it is minimized or gone."""

    def look(self) -> None:
        """Ask Windows about every followed window again, for what came without an event."""
```

- The thread has its own message loop and sets its hooks inside it, as `ChromeVideos._listen` in `video/chrome.py` does: `SetWinEventHook` out of context, for the process of each followed window, for `EVENT_OBJECT_DESTROY` 0x8001 to `EVENT_OBJECT_LOCATIONCHANGE` 0x800B and `EVENT_SYSTEM_MINIMIZESTART` 0x16 to `EVENT_SYSTEM_MINIMIZEEND` 0x17. Only events of a followed window itself count: `idObject == 0` and `idChild == 0`.
- At an event, at `follow`, at `attach` and at `look`, one function under one lock asks `windows.get_rect`, keeps the answer, and calls `windows.move(ours, rect.left + left, rect.top + top)` if something is attached and the window has a place. Nothing else moves the sheet.
- `App` owns one `WindowEvents`, starts and stops it as it does `self.videos`, hands it to every `Scorebug`, and calls `look()` in `_look_around`, which runs once a second. `Scorebug.update` takes the window's place from `find_rect` and no longer from `windows.get_rect`; it follows its window from `__init__` and forgets it in `close`.
- `Sheet.put(area)` no longer moves by itself: `Sheet(parent, on_put: Callable[[Rect], None] | None = None)` calls `on_put(area)` when its place against the watched window or its size changed, and `Scorebug` answers with `events.attach(self.handle, self.sheet.handle, area.left - rect.left, area.top - rect.top)`.

- [ ] **Step 1: Write the failing tests** in `tests/unit/scorebug/test_window_events.py`, calling the event procedure directly and with stand-ins for `windows.get_rect` and `windows.move`:
  - `test_a_move_is_known_at_once_and_ours_moves_with_it`.
  - `test_an_event_of_a_child_or_of_the_mouse_pointer_does_not_count` (`idObject` or `idChild` not 0).
  - `test_an_event_of_another_window_does_not_count`.
  - `test_a_minimized_window_has_no_place_and_ours_stays` (Review Focus 2), and restored: ours is moved to the right place.
  - `test_two_windows_each_move_their_own` (Review Focus 3).
  - `test_a_window_that_is_gone_is_no_error` (Review Focus 4): `get_rect` gives None, an event still comes, nothing is moved; after `forget`, an event does nothing.
  - `test_a_look_finds_what_came_without_an_event`.
  - `test_a_real_window_reports_its_moves`: a real Tk window of another process, started as `tests/unit/scorebug/test_windows.py` starts one, moved by `SetWindowPos`; within a second `find_rect` has the new place.
  - In `tests/unit/scorebug/test_app.py`: `test_the_place_comes_from_the_events` (`windows.get_rect` is not called in `update`), `test_a_look_around_asks_again`.
- [ ] **Step 2: Run them; they fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run `tests/unit/scorebug/test_window_events.py`, `test_sheet.py`, `test_app.py`, `test_chrome_app.py`; they pass.**
- [ ] **Step 5: Commit.** `scorebug: follow a window by what Windows reports`

### Task 10: Docs

**Files:**
- Modify: `docs/design/scorebug.md`, `docs/design/TODO/scorebug-obs-support.md`, `README.md`, `docs/usage/scorebug.txt`, `TODO.md`

- [ ] **Step 1: Read both design docs end to end** and bring them in line with the code: the one window and its name, the two places, the room, the key and its notice, staying on the screen and being painted empty, the notices no longer being a window of their own, following by events and the look once a second, the game without a capture, the picture never smaller than its real size, the table of the code, and the limits.
- [ ] **Step 2: Correct the wording** in the two design docs and the two READMEs: "the score" becomes "the score bug" wherever it means the thing on the screen; where it means the points it stays.
- [ ] **Step 3: `docs/design/TODO/scorebug-obs-support.md`:** take out what is built now. The scenes for the commissioner, the other ways and every open point stay.
- [ ] **Step 4: `TODO.md`:** new ticked lines at the top, one for each thing a user notices: the one window named Scorebug that a recorder can take; two places and the new notice; following by what Windows reports; no capture of the game. The line for OBS stays open.
- [ ] **Step 5: Commit.** `docs: scorebug: the one window, two places, following`

### Task 11: Checks, review and report

- [ ] **Step 1: Run once,** each as its own command: `uv run pytest --no-cov` with every test file that this branch changed or added, then `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`. Fix the cause of whatever fails and run only that one again.
- [ ] **Step 2: Have one fresh reviewer, on Opus at high effort, review the whole branch** against the spec and this plan. It reads only; it runs no tests and no checks. Fix every issue it finds that you agree with, large or small, and run again only what the fixes touch.
- [ ] **Step 3: Report.** One short line for each change. Then: every expected value in a test that changed, with the old and the new value and why; what the owner has to try on the real thing, from the spec's list; what was not done. Do not merge.
