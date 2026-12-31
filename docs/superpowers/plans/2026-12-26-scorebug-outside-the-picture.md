# Scorebug above and under the picture: plan

> **For agentic workers:** use superpowers:executing-plans. Steps use checkboxes.

**Goal:** three places for the scorebug: right above the picture, on it, right under it.

**Architecture:** the place is one value, `Look.edge`, with three choices. `Scorebug` asks at
every update whether the chosen place has room, and passes the one that counts to the
overlay. The overlays only work out where that is. Everything that hides or fades asks
whether the place that counts is outside the picture.

**Tech stack:** Python 3.13, tkinter, Pillow, numpy, Windows' own functions by ctypes.

**Spec:** `docs/superpowers/specs/2026-12-26-scorebug-outside-the-picture-design.md`

## Global constraints

- The places are saved as `top` (above the picture), `bottom` (on it) and `under`. Settings
  files from before have the first two, and so go on: the old top becomes above.
- The old top of the picture is gone for good, with everything that was only for it.
- Shortcuts: `up` is `Ctrl+Alt+Up`, `down` is `Ctrl+Alt+Down`; `top_or_bottom` is gone, and
  a settings file that still has it stays valid.
- The strip behind FOX: `(0, 110, 0)`, and only outside the picture.
- Notices: `No room above the picture`, `No room under the picture`.
- In game coordinates the picture goes from `FIELD_TOP` (21) to `GAME_HEIGHT` (480).
- At the bottom of the picture nothing changes: every existing test there keeps its expected
  values. A test of the old top goes, or turns into one of the new place.
- Text files are UTF-8 with CRLF and a final newline.

## Review focus

1. A window behind the game, or the bare desktop, under the scorebug: it must show.
2. A second game's window that lies there, behind the first and then in front of it.
3. The room comes and goes while the window is dragged, and with the taskbar on any side.
4. A two-point play, a flag and a new down while it is outside, on FOX and on NBC.
5. Going from outside to the picture while the scoreboard is up or the ball is snapped: the
   rules for hiding must count at once, and the fade must not start from nothing.

## Task 1: places and shortcuts

**Files:** `src/athc/scorebug/picture.py`, `look.py`, `keys.py`, `scorebug.py` (`obey`),
`tests/unit/scorebug/test_look.py`, `test_keys.py`, `test_settings.py`, `test_app.py`,
`tests/ai_driven/trial.py`

**Produces:**
- `picture.ABOVE, ON, UNDER = "top", "bottom", "under"`, and `picture.PLACES` with all three
  in this order. `TOP` and `BOTTOM` of `look.py` go.
- `Look.move(steps: int) -> None`: -1 is up, 1 is down, and it stops at the ends.
  `Look.switch_edge` and `Look.at_top` go.
- `keys.UP = "up"`, `keys.DOWN = "down"`, with `WHAT_THEY_DO`: "Move up, as far as above the
  picture" and "Move down, as far as under the picture". `"top_or_bottom"` joins `GONE`.

- [x] Tests: from `ON`, one press down gives `UNDER`, a second one still `UNDER`; up goes `ON`,
  `ABOVE`, `ABOVE`. Each place survives `save` and `load_look`; another word gives `ON`.
  `reset` gives `ON`. A file with `edge = "top"` gives `ABOVE`. One with `top_or_bottom`
  loads.
- [x] Build it. Tests that press `TOP_OR_BOTTOM` to go to another place and back press `UP`
  and `DOWN`.
- [x] Run `tests/unit/scorebug/test_look.py tests/unit/scorebug/test_keys.py tests/unit/scorebug/test_settings.py`, and from
  `tests/unit/scorebug/test_app.py` the tests that press these keys. Commit.

## Task 2: what Windows knows

**Files:** `src/athc/scorebug/windows.py`, `tests/unit/scorebug/test_windows.py`

**Produces:**
- `windows.is_free(handle: int, area: Rect) -> bool`: no window *in front of* this one lies on
  one of the area's four corners or its middle. Nothing is moved to the window's edge, and a
  point off every screen is free. A window at a point is in front if `EnumWindows`, which goes
  from the topmost down, meets it before `handle`.
- `windows.get_work_area(x: int, y: int) -> Rect | None`: the part without the taskbar of the
  screen that has this point or is nearest to it (`MonitorFromPoint`, `GetMonitorInfoW`).

- [x] Tests, with stand-ins as in `test_windows.py`: ours, a child of ours, the desktop and a
  window behind ours are free; one in front on each of the five points is not.
- [x] Build it, run `tests/unit/scorebug/test_windows.py`, commit.

## Task 3: where the score goes

**Files:** `src/athc/scorebug/bars.py`, `bar_overlay.py`, `overlay.py`, `tests/unit/scorebug/test_bars.py`,
`test_bar_overlay.py`, `test_overlay.py`, `tests/ai_driven/desk.py`

**Produces:**
- `Bar.straight: tuple[float, float] | None = None`: the rows of the plate, in its pixels,
  where its straight upper and lower edges are; without it the first and the last. Measured
  on bars drawn 1000 wide, as parts of the height: NBC 35/146 and 108/146, Prime and its PNFL
  version 2/111 and 100/111, Netflix 0 and 102/126. Check them against the plates; the bar
  must have no gap to the picture anywhere along that edge.
- `Bar.ground: Color | None = None`: FOX has `(0, 110, 0)`.
- Both overlays: `change(..., edge: str = ON)` in place of `at_top`, and
  `move_to(edge: str) -> None`, which is cheap and draws nothing again but FOX's strip.
  `picture.top_edge` loses its `at_top`, or goes if nothing needs it.
- Both overlays: `needs(window: Rect, picture: Picture, edge: str) -> Rect`, the rectangle
  that the bar takes outside the picture, without what hangs over it and without a tab.
- `area` and `show` follow the edge. The strip lies behind FOX's own rows, not behind a tab.

- [x] Tests, for every style and both places outside: the straight edge is within one pixel
  of the picture's edge, at sizes 0, 100 and 200; NBC hangs over the picture on the right
  side; a tab moves the bar nowhere; `area` is what `show` takes. FOX: every pixel of its
  rows is opaque outside, the corners are `(0, 110, 0)`, and on the picture it is as before,
  pixel for pixel. No other style changes by going outside.
- [x] Build it, run the tests of these three files that touch places and FOX, commit.

## Task 4: when it shows

**Files:** `src/athc/scorebug/scorebug.py`, `tests/unit/scorebug/test_app.py`

**Consumes:** all of the above.

**Produces:** `Scorebug._pick_place(window, picture) -> str`: the chosen place, or `ON` if
`needs` does not fit between the top and the bottom of the work area at the bar's middle on
the picture's edge. It counts for everything in that update. The rule that the score makes
way for the play results at the top goes from `_find_percent`.

Both overlays: `body_area`, the part of `area` that another window must not cover. It is all
of it, but on NBC only the main bar (`Bar.is_free_beyond`), and above the picture without the
tab of a two-point play. `is_free` and `is_clear` are asked for it. Added by the owner's
decision after the review.

- [x] Tests: on NBC, in all three places, a window over only the top of the circle, or its
  bottom and the piece with the down, hides nothing. One on a corner or on the middle of the
  main bar does.
- [x] Tests: with room to the pixel it is outside, with one pixel less it is on the picture;
  the look still says `UNDER`, and with room it is back; the same for `ABOVE`. The notice
  comes on the press, only without room, and for both ends.
- [x] Tests: outside it is solid at once over the scoreboard at 0 % and 7 %, at the snap with
  `hide_at_snap`, with the results up, and with the menu up; it is there and gone without a
  fade; an injury message cuts nothing off; a window in front hides it, one behind does not,
  and the same for a notice without a score.
- [x] Tests: without room, all rules of the picture count, with their fades.
- [x] Build it. `_Fade` gets a way to be at its goal at once. Run the tests of `test_app.py`
  that touch the place, hiding, fading and notices. Commit.

## Task 5: look at it, docs, checks

- [x] Draw every style above and under a real frame of `tests/unit/scorebug/data/frames`, on a light and a dark
  background, into one picture in the scratchpad. Look at it: no gap, NBC's circle and its
  piece with the down as in the spec, FOX readable. Send it with the report.
- [x] Docs: `docs/design/scorebug.md` (points 8 and 9, and wherever else it names
  the places), the table in `README.md`, `tests/ai_driven/README.md` if it names the key, and
  one ticked line at the top of `TODO.md`.
- [x] Review of the whole branch, then fix what is right.
- [x] Once, after the last edit: the tests of every changed test file, in parts that run at the
  same time, plus `uv run ruff check .`, `uv run ruff format .` and `uv run pyright`.
