# The place above the picture: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the score bug has three places again, above the picture, on it and under it,
and the one window holds all three.

**Architecture:** `main` still has the place above: its code and its tests. This branch
took it out when it made the one window. The place comes back as `main` has it, fitted to
the one window, and the window's area grows by the room above the picture.

**Tech Stack:** Python 3.13, Tk, ctypes, NumPy, Pillow, pytest, ruff, pyright, uv.

**Spec:** [docs/superpowers/specs/2026-12-31-scorebug-place-above-design.md](../specs/2026-12-31-scorebug-place-above-design.md)

## Global Constraints

- Work in this worktree, on the branch `worktree-live-game-detection`. No other worktree,
  no merge, nothing on `main`.
- `main` is the reference for the place above. Read its version of a file with
  `git show main:<path>`, and see what this branch took out with `git diff main -- <path>`.
- The expected values of `main`'s tests of the place above are authoritative. They change
  only where the one window changes how a test reads a place (the drawn place, not a
  window's own), and where the spec says so. Every other difference goes into the report,
  with the old value, the new one and the reason.
- Nothing about the place on the picture or under it changes, and no test of those
  changes its expected values, but for the window's top and height in Task 2.
- Room is checked as this branch checks it: `windows.is_on_screens` on the rectangle that
  `needs` gives.
- One command per call, never chained. Run only the tests of the files a task changes:
  `uv run pytest --no-cov tests/unit/scorebug/test_<module>.py`. Never `uv run pytest` alone.
- `uv run ruff check .`, `uv run ruff format .` and `uv run pyright` run once, after the
  last edit, review fixes included.
- Every text file is UTF-8 with CRLF and a final newline.
- A commit after each task: one short line of about 60 characters, no body, nothing about
  any AI tool.
- In the docs the thing on the screen is the "score bug", and "scorebug" is the program.

## Review Focus

- **The score bug above the picture is cut off at the window's top:** the tallest style
  at the largest size, and a bar with a two-point play's tab above it, at the scales
  1.04865 and 1.25. Pinned in Task 2.
- **FOX's ground touches the picture above it:** its 2 pixels count above as they do
  under. Pinned in Task 1 and Task 2.
- **Room above at a screen's upper edge:** on the edge it is above, one pixel higher it
  is on the picture and the key says so. Pinned in Task 3.
- **The place under the picture moved or lost room** because the window's top moved.
  Pinned in Task 2: the window's lower edge is where it was.
- **A settings file from before:** `edge = "top"` is above again, and above without room
  shows on the picture and comes back with room. Pinned in Task 1 and Task 3.

---

### Task 1: The three places, and a bar or the plain text above the picture

**Files:**
- Modify: `src/athc/scorebug/picture.py`, `src/athc/scorebug/bars.py`, `src/athc/scorebug/look.py`,
  `src/athc/scorebug/bar_overlay.py`, `src/athc/scorebug/overlay.py`
- Modify: `src/athc/scorebug/scorebug.py` (only the three calls below)
- Test: `tests/unit/scorebug/test_look.py`, `tests/unit/scorebug/test_live_game.py`, `tests/unit/scorebug/test_bar_overlay.py`,
  `tests/unit/scorebug/test_overlay.py`

**Interfaces:**
- Produces, all as on `main`:
  - `picture.py`: `ABOVE, ON, UNDER = "top", "bottom", "under"`,
    `PLACES = (ABOVE, ON, UNDER)`, `Picture.find_edge(self, place: str) -> float`
  - `bars.py`: `Bar.lower_above: int | None = None`, NBC's `lower_above=136`,
    `last_row_above(bar: Bar, width: int) -> int`
  - `BarOverlay.needs(self, window: Rect, picture: Picture, edge: str) -> Rect`
  - `Overlay.needs(self, window: Rect, picture: Picture, edge: str) -> Rect`

- [x] **Step 1: Bring the tests back.** In the four test files, every test of the place
  above that `git diff main -- tests/unit/scorebug/<file>` shows as removed or narrowed comes back with
  `main`'s expected values, read through this branch's helpers (`Drawing`, `drawing_of`,
  the `sheet` fixture). Among them: `PLACES == (ABOVE, ON, UNDER)`, the key's order,
  `edge = "top"` read as `ABOVE`, `find_edge(ABOVE)` on the game's drawing area, a bar's
  straight edge on the picture's edge above it, NBC's box for the down, FOX's field and
  its 2 pixels above, the tab of a two-point play above ESPN's bar.
- [x] **Step 2: Run them and see them fail.** One call per file. Expected: failures for
  `ABOVE`, `last_row_above` and the third argument of `needs`.
- [x] **Step 3: Put the code back** in the five source files, as `main` has it: the
  constants, `find_edge(place)`, `lower_above` and `last_row_above`, `needs` with its
  `edge`, the place of a bar above the picture in `_find_place`, and in `body_area` the
  bar without its tab above the picture. Only what belongs to the place above: the one
  window's drawing (`self.sheet.draw`) stays. The comment at `Bar.apart` says "above or
  under" again.
- [x] **Step 4: Keep `scorebug.py` running** until Task 3: `_has_room_under` asks
  `needs(window, picture, UNDER)`, `_is_clear` asks `needs(window, picture, self.place)`,
  and `_is_on_page` asks `picture.find_edge(self.place)`.
- [x] **Step 5: Run the four test files.** Expected: all pass.
- [x] **Step 6: Commit.** `scorebug: the place above the picture is drawn again`

### Task 2: The window's room above

**Files:**
- Modify: `src/athc/scorebug/sheet.py`
- Test: `tests/unit/scorebug/test_sheet.py`

**Interfaces:**
- Consumes: `ABOVE`, `Picture.find_edge`, `last_row_above`, `needs(..., edge)` of Task 1.
- Produces: `find_room_above(scale: float) -> int`, cached like `find_room_under`.
  `find_area(window: Rect, picture: Picture) -> Rect` keeps its signature.

- [x] **Step 1: Write the failing tests** in `tests/unit/scorebug/test_sheet.py`.

  `test_the_area_goes_with_the_picture` gets these in place of its lines for the top and
  the height; the left edge, the width and the move stay:

  ```python
  line = round(40 + picture.find_edge(ABOVE))
  assert area.top == line - find_room_above(scale)
  # Its lower edge is where it was before it had room above.
  bottom = round(40 + picture.top) + round(picture.end * scale) + find_room_under(scale)
  assert area.top + area.height == bottom
  ```

  New, beside `test_the_sheet_holds_every_style_under_the_picture` and built like it:

  ```python
  TWO_POINT = Display(
      "Denver", 28, "Minnesota", 14, away_has_ball=True, play=Play.TWO_POINT
  )


  @pytest.mark.parametrize("picture", PLACES)
  @pytest.mark.parametrize("is_two_point", [False, True])
  @pytest.mark.parametrize("style", STYLES)
  def test_the_sheet_holds_every_style_above_the_picture(
      sheet, style, is_two_point, picture
  ):
      # The same score and drawing as in the test for under the picture, but with
      # TWO_POINT for a bar when is_two_point, and drawing.move_to(ABOVE).
      area = find_area(WINDOW, picture)
      starts = round(WINDOW.top + picture.find_edge(ABOVE))
      assert area.left <= taken.left
      assert taken.left + taken.width <= area.left + area.width
      assert area.top <= taken.top <= starts
      assert taken.top + taken.height <= area.top + area.height


  def test_the_room_above_the_picture_is_that_of_the_tallest_style():
      line = round(WINDOW.top + PLACES[0].find_edge(ABOVE))
      rooms = []
      for style in BARS:
          bar = BarOverlay.__new__(BarOverlay)
          bar.change(style, "helmet", Look(style, MOST).share)
          rooms.append(line - bar.needs(WINDOW, PLACES[0], ABOVE).top)
      assert find_room_above(1.25) >= max(rooms) + 1
      assert find_room_above(1.25) < 2 * max(rooms)
      assert find_room_above(2.5) > find_room_above(1.25)


  def test_fox_is_the_tallest_above_and_keeps_its_two_pixels():
      line = round(WINDOW.top + PLACES[1].find_edge(ABOVE))
      bar = BarOverlay.__new__(BarOverlay)
      bar.change("fox", "helmet", Look("fox", MOST).share)
      needs = bar.needs(WINDOW, PLACES[1], ABOVE)
      assert needs.top + needs.height == line - 2
      assert find_room_above(PLACES[1].scale) == line - needs.top + 1
  ```

- [x] **Step 2: Run `tests/unit/scorebug/test_sheet.py` and see them fail.** Expected:
  `find_room_above` is not there.
- [x] **Step 3: Write `find_room_above` and change `find_area`.** The room above is the
  most that any style takes above the row `find_edge(ABOVE)` at the largest size: the
  plain text's height, and for a bar its `apart`, its `last_row_above` and what a
  two-point play has above it; one pixel more for the rounding. The area's top is that
  row less the room, and its lower edge stays where it is. The module's first lines and
  `find_area`'s say that the window holds the room above too.
- [x] **Step 4: Run `tests/unit/scorebug/test_sheet.py`.** Expected: all pass.
- [x] **Step 5: Run the other tests that use the window's area:**
  `tests/unit/scorebug/test_bar_overlay.py`, `tests/unit/scorebug/test_overlay.py`, `tests/unit/scorebug/test_notice.py`,
  `tests/unit/scorebug/test_window_events.py`, `tests/unit/scorebug/test_capture.py`, one call each. Expected: all
  pass with no expected value changed.
- [x] **Step 6: Commit.** `scorebug: the one window has room above the picture`

### Task 3: Picking the place, the key and its messages

**Files:**
- Modify: `src/athc/scorebug/scorebug.py`
- Test: `tests/unit/scorebug/test_app.py`, `tests/unit/scorebug/test_chrome_app.py`

**Interfaces:**
- Consumes: `ABOVE`, `PLACES`, `needs(..., edge)`, `find_edge(place)` of Task 1.
- Produces:
  - `NO_ROOM: dict[str, str] = {ABOVE: "No room above the picture", UNDER: "No room under the picture"}`
  - `Scorebug._has_room(self, place: str, window: windows.Rect, picture: Picture) -> bool`,
    in place of `_has_room_under`
  - `Scorebug._pick_place` returns the chosen place if it has room, else `ON`
  - `Scorebug._say_no_room(self, now: float) -> None`, as on `main`;
    `_go_to_the_other_place` goes

- [x] **Step 1: Bring the tests back** in both files, as in Task 1: the three places in
  every test that runs through them, the key's order, both messages, a chosen place
  that is kept without room and taken again with room, a page in Chrome with and without
  room above, and the fakes' `needs(self, window, picture, edge)`. The tests of this
  branch for a key that changes nothing without room, and for `Not enough room for the
  score bug`, are replaced by `main`'s: the spec takes that behavior back.
- [x] **Step 2: Room at the limit, with this branch's rule.** `main` tested room on the
  picture's own screen; here it is `windows.is_on_screens`, fed through
  `windows.list_work_areas` as this branch's tests of the place under the picture do.
  For above and for under, each: the score bug's outer edge on the screen's edge has the
  place; one pixel past it the score bug is on the picture, and the key says that
  place's message. And with the game itself in full screen (`beside_allowed` is False):
  on the picture for both places, with the message of the place that was picked.
- [x] **Step 3: Run both files and see them fail.**
- [x] **Step 4: Change `scorebug.py`:** `NO_ROOM`, `_has_room`, `_pick_place`, the key
  (each press is `self.look.next_place()`, and after the overlay is picked
  `_say_no_room` once, as on `main`), and the calls of Task 1, Step 4 with the real
  place. The rule for the game in full screen stays in `_has_room`, for both places.
- [x] **Step 5: Run both files.** Expected: all pass.
- [x] **Step 6: Commit.** `scorebug: three places again, with main's key and messages`

### Task 4: Docs

**Files:**
- Modify: `docs/design/scorebug.md`, `README.md`, `docs/usage/scorebug.txt`,
  `docs/design/scorebug-new-season.md`, `docs/design/TODO/scorebug-obs-support.md`, `TODO.md`

- [x] **Step 1: `docs/design/scorebug.md`,** read end to end: three places, how the key
  goes through them, room above and under, both messages, a bar's rows above the picture
  (NBC's box, the tab of a two-point play), FOX's ground and its 2 pixels "above it and
  under it" again, and the window: its area with both rooms and its size beside the game
  at its real size, worked out with the code and not taken from the spec.
- [x] **Step 2: `README.md` and `docs/usage/scorebug.txt`:** the three places and both
  messages, in `main`'s words where it has them, with "score bug" as this branch says it.
- [x] **Step 3: `docs/design/scorebug-new-season.md`,** step 7: both straight edges count again, above
  the picture and under it, and a bar above the picture must not reach down to the
  results of a play, as NBC's would.
- [x] **Step 4: `docs/design/TODO/scorebug-obs-support.md`:** in "What is built" the window's new
  size and where it lies against the game's window. The part "The place above the game"
  now says: the place is back in every window since 2026-12-31, the window holds both
  rooms, a scene leaves the room it does not show outside its canvas, none of it was
  tried in OBS, and a rule that keeps the game itself from going above may come later.
  Its table of ways goes.
- [x] **Step 5: `TODO.md`,** a new first entry, ticked:
  `- [x] Three places for the score bug again: above the picture, on it and under it, all in the one window`
- [x] **Step 6: Commit.** `docs: scorebug: the place above the picture is back`

### Task 5: Checks, review, report

- [x] **Step 1:** `uv run ruff check .`, then `uv run ruff format .`, then
  `uv run pyright`, one call each. Fix the cause of anything they find, and run only that
  one again.
- [x] **Step 2: One fresh reviewer, on Opus at high effort,** reads the change since the
  commit `docs: scorebug: design and plan for the place above`, with the spec and this
  plan. The reviewer runs no check and takes the results from the builder.
- [x] **Step 3: Fix** every issue the review finds that should be fixed, major and minor
  alike, then run the affected tests and the three checks of Step 1 once more.
- [x] **Step 4: Commit** the fixes, and report: the commits, the checks and their
  results, the review's findings and what became of each, every expected value that
  differs from `main`'s with the reason, and the window's size beside the game.
