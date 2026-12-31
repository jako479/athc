# Each network's own text change: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every bar style changes its down as its own network does, with the same motion, shading and timing.

**Architecture:** `bars.py` draws a bar in layers: all of it, without its text, and the text alone. A new module `changes.py` holds one change per network, as tables of measured numbers and a function that puts the layers together for a moment in time. `BarOverlay` picks and runs the change, and draws a new clock in the background meanwhile.

**Tech stack:** Python 3.13, numpy, Pillow, tkinter, pytest.

**Spec:** `docs/superpowers/specs/2026-12-27-scorebug-network-transitions-design.md`

## Global constraints

- The plain text style (`overlay.py`) looks and behaves as today, its lone third down of 1.0 second included.
- `prime_pnfl` and `world_pnfl` do the same as `prime` and `world`: changes go by `bar.plate`.
- FLAG is there at once, also in the middle of a change.
- On a third down the distance can be read 1.5 seconds after the down changes, on every bar.
- Nothing is animated when the bar was hidden, or got another size or style.
- Only the change's own part of the bar comes from it. All else is the bar as it is now.
- At its start a change shows exactly the old bar, at its end exactly the new one.
- Text files are UTF-8 with CRLF and a final newline. No AI tool is mentioned anywhere.
- Never run all tests. During a task run only its own; at the very end, once, the affected test files plus `ruff check`, `ruff format` and `pyright`. No baseline runs.
- Tests that open windows are the existing kind in `test_bar_overlay.py`; open no other window on the owner's screen, and no sound.
- One short line per commit, about 60 characters.
- The real frames are the networks' footage: they never go into the repository.

## Review focus

1. A clock ticks in the middle of a change: the animation goes on without a stop, and the clock is right within a tenth of a second. (Task 2)
2. The smallest bar, 10 pixels wide: every change runs without an error. (Task 2)
3. `away_has_ball` is None before or after: the change runs, with the box in `box_color`. (Task 5)
4. The bar is cut off by an injury message, or see-through, during a change: both stay so. (Task 2)
5. The ball goes over and back within one change: it ends on the right team's side and color. (Task 5)

## Measured numbers

From real 2026 games. Seconds from the last unchanged frame; pixels are those of the plate, which are those of a 1080p picture. Between two entries the value goes in a straight line; before the first and after the last it stays. These go into `changes.py` as they are. Opacity and strength are from 0 to 1.

**World**, box 317 wide. Old text to the right: 0:0, .033:4, .067:14, .1:30, .133:58, .167:96, .2:154, .234:317. New text: .2:-317, .234:-184, .267:-144, .3:-110, .334:-80, .367:-58, .4:-40, .434:-26, .467:-16, .5:-8, .534:-4, .567:-2, .6:0. Gone .234, readable .5, lasts .6.

**Netflix.** Old text down, at 1/60 second each from .017: 1, 1, 2, 3, 3, 4, 5, 6, 7, 8, 10, 11, 13, 14, 16, 18, 21, then gone. It is cut off at row 38. New text: opacity .25:0, .584:1; down .25:-5, .584:0. Gone .3, readable .55, lasts .584.

**Prime, down alone.** Clipped at the box. Old text down: .033:1, .067:2, .1:4, .133:6, .167:10, .2:17, .234:28, .267:50. New text down: .2:-50, .234:-32, .267:-20, .3:-12, .334:-8, .367:-5, .4:-3, .434:-2, .467:-1, .5:0. Gone .267, readable .367, lasts .5.

**Prime, all other texts.** Two stripes, with edges that lean: x is given at row 14 and gets smaller by .34 per row downward.
- First stripe, left edge: .033:475, .067:490, .1:501, .133:510, .167:519, .2:526, .234:531, .267:535, .3:537, .334:539, .367:540, .4:542, .434:544, .467:546. Right edge: .033:511, .067:569, .1:640.
- Second stripe, right edge: .067:380, .1:457, .133:490, .167:508, .2:520, .234:527, .267:530, .3:534, .334:536, then with the first's left edge. Left edge: .067:360, .1:389, .133:395, .167:401, .2:405, .234:409, .267:413, .3:416, .334:419, .367:421, .4:423, .434:425, .467:429.
- Opacity left of the second stripe, from the box's edge: .067:0, .1:.87, .133:.82, .167:.76, .2:.68, .234:.57, .267:.44, .3:.32, .334:.17, .367:.03, .4:0. Of the second stripe: .2:1, .234:.95, .267:.89, .3:.83, .334:.72, .367:.61, .4:.44, .434:.26, .467:.11, .5:0. Of the first: .1:1, .133:.97, .167:.95, .2:.89, .234:.83, .267:.72, .3:.61, .334:.44, .367:.3, .4:.16, .434:0.
- Color: `down_color` of the new text; the box's upper half has 24 more in each channel. A line 4 wide on the second stripe's left edge and between the stripes is halfway to white.
- Old text: opacity .267:1, .367:0, under the stripes. New text over them: opacity .234:0, .267:.1, .3:.3, .334:.55, .367:.8, .4:1; right .267:-43, .3:-40, .334:-37, .367:-27, .4:-17, .434:-11, .467:-7, .5:-4.5, .534:-2.7, .567:-1.5, .6:0. Gone .367, readable .434, lasts .6.

**ESPN.** Light of the box: .033:.26, .067:.43, .1:.6, .133:.74, .167:.88, .2:1, .267:1, .3:.98, .334:.9, .367:.82, .4:.74, .434:.67, .467:.6, .5:.54, .534:.43, .567:.35, .6:.23, .634:.15, .667:0. At light 1 a pixel is `.74 * shade ** .6` of the way to white, `shade` being its brightness against the box's brightest. Old text: 0:1, .033:.85, .067:.73, .1:.58, .133:.4, .167:.23, .2:0. New text: .234:.05, .267:.34, .3:.62, .334:.76, .367:.92, .4:1. The box takes its new color at .217. Gone .2, readable .367, lasts .667.

**FOX.** Old text: opacity .067:.95, .1:.35, .133:0; right .033:-1, .067:-3, .1:-9. New text: opacity .767:0, .8:.05, .834:.2, .867:.4, .9:.7, .934:1; right .8:19, .834:15, .867:11, .9:9, .934:7, .967:5, 1.0:3, 1.034:2, 1.068:1, 1.1:0. Gone .133, readable .934, lasts 1.1. On a third down, to it alone and from there to its distance, all times of the new text are .55 earlier: readable .384, lasts .55.

**NBC.** Old arrows inward: .1:3, .133:4, .167:7, .2:10, .234:15, .267:20, .3:24, .334:26, .367:28; opacity .334:1, .4:0. New arrows inward: .367:106, .4:62, .434:54, .467:47, .5:42, .534:34, .567:28, .6:23, .634:18.5, .667:15.5, .7:12.5, .734:10, .767:8, .8:6.5, .834:5, .867:4, .934:3, .967:2, 1.03:0; they are not there before .367. Old text: .3:1, .334:.4, .367:0. New text: .4:0, .434:.1, .467:1. Gone .367, readable .467, lasts 1.03.

**CBS**, all by distance from the middle of the box, which is 146 to each side.
- Seam, outer edge: .033:1, .067:7.5, .1:13, .133:17, .167:28, .2:48, .234:95, .267:140, .3:146. Inner edge: .067:0, .1:6, .133:9.5, .167:16, .2:26, .234:46, .267:95, .3:146. Between them the new box's color times .67, inside the new box. The old box and text only show outside.
- Ring, outer edge at the box's top and foot: .3:113, .367:113, .4:133, .467:133, .5:160; inner edge: .3:71, .334:74, .367:76, .4:77, .467:83, .5:86, .534:90, .6:95, .634:100, .667:106, .7:111, .734:113, .767:116, .8:120, .834:126, .867:131, .9:146. At the middle row both are 13 further out, in a straight line from there to the top and the foot. The inner edge is soft, over 15 pixels. Color: the box's times 2, at most 255. Strength: .267:0, .3:.6, .334:1, .7:1, .734:.96, .767:.93, .8:.9, .834:.84, .867:.66, .9:.41, .934:.1, .967:0.
- New text, only inside the inner edge of the seam: opacity .167:0, .2:.15, .234:.3, .267:.45, .3:.57, .334:.7, .367:.83, .4:.98, .434:1. Its letters keep their size, and their distance from the text's middle is .267:.85, .3:.9, .334:.93, .367:.945, .4:.95, .434:.96, .5:.97, .6:.98, .7:.986, .8:.993, .9:1 of the usual. Gone .3, readable .4, lasts .967.

**FOX, the ball to the other team.** Closing, visitors' box, x from its left edge of 280: right end of the color .033:278, .067:274, .1:269, .133:262, .167:252, .2:242, .234:230, .267:216, .3:197, .334:174, .367:147, .4:84, .434:22, .467:-18. Right end of the white behind it: 0:280, .167:279, .2:275, .234:270, .267:249, .3:226, .334:208, .367:180, .4:137, .434:51, .467:17, .5:-3, .534:-15, .567:-19. The box with its text and play clock slides left as well: .133:0, .167:-2, .2:-6, .234:-10, .267:-16, .3:-22, .334:-30, .367:-38, .4:-44; what is left of the box's own edge by more than 20 is not there. The home team's box mirrors this, its text not. Then the new box opens the same way backward. Gone .467, readable 1.0, lasts 1.134.

**NBC, the ball to the other team.** Closing: text .033:.95, .067:0, .133:0, .167:.15, .2:1, .234:.6, .267:.4, .3:.2, .334:0; light added, of 255: .1:0, .133:9, .167:0, .2:20, .234:36, .267:29, .3:32, .334:27; strip .334:1, .367:.6, .4:0. Then opening, from .4 on: strip .033:.1, .067:.4, .1:.8, .134:1; light .033:4, .067:20, .1:30, .134:35, .167:34, .2:29, .234:27, .267:14, .3:4, .334:0; text and arrows .2:0, .234:.25, .267:1. Gone .4, readable .667, lasts .734.

**Netflix and World, the arrow for the ball:** old one 0:1, .1:0; new one from `gone` on, 0 to 1 in .25.

**ESPN's logo.** Logo .033:.3, .067:.5, .1:.7, .133:.9, .167:1. Team's color of the box: 0:1, .033:.6, .067:.5, .1:.3, .133:.1, .167:0. Old text .1:1, .133:.8, .167:.35, .2:0. Lasts .2.

**ESPN, from its logo to a down** (`espn_1719.2`). Light, against the lightest of a new down: .033:.05, .067:.19, .1:.33, .133:.47, .167:.6, .2:.69, .234:.77, .267:.77, .3:.75, .334:.73, .367:.66, .4:.59, .434:.51, .467:.4, .5:.31, .534:.22, .567:.11, .6:0. The box from black to the team's color: .167:0, .2:.15, .234:.2, .267:.42, .3:.77, .334:.89, .5:.94, .6:1. Logo: 0:1, .067:.97, .1:.9, .133:.76, .167:.6, .2:.42, .234:.15, .267:.05, .3:0. New text: .167:0, .2:.1, .234:.5, .267:.7, .3:1. The triangle goes over at .267. Gone .3, readable .3, lasts .6.

**Netflix's logo.** Old text cut off from its foot upward, share gone: .033:0, .067:.35, .1:.6, .133:.85, .167:1. Letters, each uncovered from left to right: N .3 to .5, E .47 to .7, T .7 to .83, F .83 to .93, L .93 to 1.03, I 1.03 to 1.13, X 1.13 to 1.43. N comes from no opacity to all of it in that time. What is there of the word is always in the middle of its place. Lasts 1.43.

**Prime's banner.** There at once. Words 1.8 times their size until .567, then .6:1.7, .634:1.6, .667:1.45, .7:1.25, .734:1.2, .767:1.1, .8:1.05, .934:1. Each row repeats the name of the show to both sides. Second row to the right: .033:89, .067:70, .1:55, .133:40, .167:32, .2:22, .234:15, .267:9, .3:7, .334:2, .367:0; the first row the same to the left. The repeated words go from full opacity at .567 to none at .934. Lasts .934.

**Real frames** to compare with: `<scratchpad 508688467105>\work\full\*.pkl`, each a pickled dict with `frames`, a list of (video time, JPEG as a numpy array of rows 800 to 1079). They open with the Python at `<scratchpad 903898277233>\down-timing\venv\Scripts\python.exe`, which has OpenCV and numpy. `..\look\strip.py` there lays frames side by side.

## Files

- Create `src/athc/scorebug/changes.py`: the tables, the change of each network, which one is due.
- Create `tests/unit/scorebug/test_changes.py`.
- Modify `src/athc/scorebug/bars.py`: layers, the closed bar, the text with its letters closer.
- Modify `src/athc/scorebug/bar_overlay.py`: runs a change; the fade and `FADE_FOR` go.
- Modify `src/athc/scorebug/scorebug.py` and `src/athc/scorebug/overlay.py`: how long the third down stands alone.
- Modify `tests/unit/scorebug/test_bars.py`, `tests/unit/scorebug/test_bar_overlay.py`, `tests/unit/scorebug/test_app.py`, `docs/design/scorebug.md`, `TODO.md`, and `CHANGELOG.md`, `STATUS.md`, `WORKLOG.md`, `README.md` where they exist and are affected.

---

### Task 1: A bar in layers

**Files:** `src/athc/scorebug/bars.py` (`draw_bar`), `tests/unit/scorebug/test_bars.py`

**Interfaces, produced:**

```python
@dataclass(frozen=True)
class Layers:
    whole: np.ndarray  # as draw_bar draws it
    empty: np.ndarray  # without what stands in the down's place, and without `marks`
    text: np.ndarray   # only what stands there, on nothing
    marks: np.ndarray  # only the two arrows of NBC's box, on nothing

def draw_layers(bar: Bar, display: Display, width: int, art: str = "helmet") -> Layers
def draw_closed(bar: Bar, display: Display, width: int, art: str = "helmet") -> np.ndarray
def draw_text(bar: Bar, display: Display, width: int, art: str = "helmet", spread: float = 1) -> np.ndarray
def picture_rows(bar: Bar, display: Display, width: int) -> int
```

`draw_closed` is the bar without its box for the down, its text and its play clock in it (FOX, NBC). `draw_text` moves the middle of each letter to `spread` times its distance from the text's middle. `picture_rows` is the height of `draw_bar`'s picture, a tab included, without drawing it.

- [x] **Step 1: Write the failing tests**, for every style in `BARS`, with a down, a down alone, FLAG, a kickoff and a two-point play:
  - `test_a_bar_is_its_empty_box_and_its_text`: `layers.whole` equals `draw_bar`; `empty` with `marks` and `text` laid on it differs from `whole` by at most 2 in every channel.
  - `test_nothing_but_the_downs_place_is_missing_in_the_empty_bar`: outside `down_shape`, or `no_down_box` where that is larger, `empty` equals `whole`.
  - `test_a_closed_bar_has_no_box`: for `fox` and `nbc`, `draw_closed` for both teams' ball is the same in both boxes, and equals a kickoff's bar there.
  - `test_letters_move_closer_but_keep_their_size`: on `cbs` at `spread=0.85` the text is 85 % as wide within 2 pixels plus one letter's width, and as high.
  - `test_tells_the_height_without_drawing`: `picture_rows` equals the drawn height for every style at widths 10, 11, 354 and 1350.
- [x] **Step 2: Run them:** `uv run pytest --no-cov tests/unit/scorebug/test_bars.py -k "empty or closed or closer or height_without"`. Expected: they fail, as the names do not exist.
- [x] **Step 3: Implement.** `draw_bar` returns `draw_layers(...).whole` as an image. A normal draw may cost at most 2 ms more than today: `empty` is a copy taken before the text, `text` and `marks` are only drawn when asked for (cached properties are fine).
- [x] **Step 4: Run them again.** Expected: pass.
- [x] **Step 5: Commit:** `scorebug: a bar can be drawn in layers`

### Task 2: Running a change, and the three that move

World, Netflix and Prime's lone down. All other styles switch at once until their task.

**Files:** `src/athc/scorebug/changes.py`, `src/athc/scorebug/bar_overlay.py`, `tests/unit/scorebug/test_changes.py`, `tests/unit/scorebug/test_bar_overlay.py`

**Interfaces, consumed:** `Layers`, `draw_layers`, `picture_rows`, `down_shape`, `down_says`.

**Interfaces, produced:**

```python
type Table = tuple[tuple[float, float], ...]  # seconds and value, in order

def at(table: Table, seconds: float) -> float
def moved(layer: np.ndarray, right: float, down: float) -> np.ndarray  # parts of a pixel too
def lay(picture: np.ndarray, layer: np.ndarray, opacity: float | np.ndarray = 1) -> np.ndarray
def mix(one: np.ndarray, other: np.ndarray, share: float | np.ndarray) -> np.ndarray

@dataclass(frozen=True)
class Scene:
    bar: Bar
    width: int
    art: str
    before: Display
    after: Display
    old: Layers
    new: Layers
    now: np.ndarray  # the whole bar as it is now, with the newest clocks

@dataclass(frozen=True)
class Change:
    lasts: float
    gone: float      # when nothing of the old text is left
    readable: float  # when the new text can be read
    paint: Callable[[Scene, float], np.ndarray]

def pick(bar: Bar, before: Display, after: Display) -> Change | None
```

Pictures of different heights are lined up at their foot. A FLAG's yellow box is `scene.old.empty` until `gone`, and the new box from then on; that holds for every change.

- [x] **Step 1: Write the failing tests of `changes.py`:**
  - `test_a_table_goes_in_a_straight_line`: `((0.1, 2), (0.3, 6))` gives 2 at 0 and 0.1, 4 at 0.2, 6 at 0.3 and 1.
  - `test_moves_by_parts_of_a_pixel`: one white pixel moved by 0.5 is half on each of two.
  - `test_starts_as_the_old_and_ends_as_the_new`: for every style and pair (new down, other team, FLAG to a down, alone, two-point), `paint` at 0 is `old.whole` in the change's part and at `lasts` is `now`, within 2.
  - `test_nothing_else_moves`: at 10 moments, all outside the change's part equals `now`.
  - `test_the_text_is_where_it_was_measured`: for `world`, `netflix` and `prime` alone at plate width, the text's columns or rows are off by the table's value, within 1 pixel, at three times each.
  - `test_the_old_text_is_gone_and_the_new_one_is_there`: at `gone` nothing of the old text is left, at `readable` the new one has 90 % of its brightness and is at most 8 pixels from its place.
  - `test_the_leagues_versions_do_the_same`.
- [x] **Step 2: Write the failing tests of the overlay,** in place of those of the fade (`test_the_box_fades_to_its_text_and_back_with_a_new_down`, `test_tells_until_when_the_box_changes`, `test_the_newest_down_comes_if_there_is_another_while_it_fades` and `covered`): the approved design replaces what they describe.
  - `test_a_new_down_runs_its_networks_change`: start, middle and end equal `paint`'s pictures.
  - `test_the_newest_text_comes_while_the_old_one_is_there`: another down before `gone` ends on the newest, at the same time as without it.
  - `test_a_text_after_that_waits_for_the_end`: another down after `gone` starts at `lasts`, straight to the newest.
  - `test_another_kind_of_change_waits_too`: on `prime`, a lone down followed at once by a distance.
  - `test_a_penalty_is_there_at_once`: also in the middle of a change; and its yellow is gone at `gone`.
  - `test_a_clock_goes_on_without_a_stop`: while a change runs, a new clock is drawn by the background worker and not in `show` or `area`; the animation's next picture comes before it is done, and it is seen once it is.
  - `test_runs_at_every_size`: widths of 10 and 11 pixels, for every style.
  - `test_stays_cut_off_and_see_through_during_a_change`.
  - Keep the tests of hiding, another size, a tab above the bar, and that nothing is painted once it is done.
- [x] **Step 3: Run both files' new tests.** Expected: they fail.
- [x] **Step 4: Implement.**
  - The time of a change starts once its layers are drawn.
  - `BarOverlay` has one background worker (`ThreadPoolExecutor(max_workers=1)`), used only while a change runs; `close` ends it. Tests can put in one that runs at once.
  - `area` and `body_area` use `picture_rows` and draw nothing.
  - One step of a change takes less than 10 ms at a scale of 2.2, on every style.
- [x] **Step 5: Run** `uv run pytest --no-cov tests/unit/scorebug/test_changes.py` and `uv run pytest --no-cov tests/unit/scorebug/test_bar_overlay.py`. Expected: pass.
- [x] **Step 6: Commit:** `scorebug: World, Netflix and Prime move a new down in`

### Task 3: The three that fade: ESPN, FOX and NBC

**Files:** `src/athc/scorebug/changes.py`, `tests/unit/scorebug/test_changes.py`

- [x] **Step 1: Write the failing tests:**
  - `test_espn_keeps_its_shading`: with a box of (222, 79, 39) at its brightest and (110, 52, 40) in its middle, at .217 seconds these are (242, 210, 206) and (178, 151, 146), each within 13.
  - `test_foxs_box_is_empty_for_a_moment`: from .133 to .767 the text's place is `empty`; the play clock never changes.
  - `test_fox_is_quick_on_a_third_down`: `readable` is .384 to the third down alone and from there to its distance, and .934 for all others.
  - `test_nbcs_arrows_leave_and_come_back_from_the_middle`: their places at .2, .4 and .7 as in the table, within 1 pixel, mirrored on the visitors' side as well.
- [x] **Step 2: Run them.** Expected: they fail.
- [x] **Step 3: Implement** the three changes with their tables.
- [x] **Step 4: Run** `uv run pytest --no-cov tests/unit/scorebug/test_changes.py`. Expected: pass.
- [x] **Step 5: Commit:** `scorebug: ESPN, FOX and NBC fade a new down in their own way`

### Task 4: The two that wipe: CBS and Prime's stripes

**Files:** `src/athc/scorebug/changes.py`, `tests/unit/scorebug/test_changes.py`

- [x] **Step 1: Write the failing tests:**
  - `test_cbss_seam_opens_from_the_middle`: along a row without text at .2, the colors change at 26 and 48 pixels from the middle, within 1, and are the box's, .67 times it and the old box's.
  - `test_cbss_ring_is_twice_as_bright_as_the_box`: at .4, 120 from the middle in the top row; 20 further out in the same row it is the box's.
  - `test_cbss_letters_move_apart`: the text's width at .3 and .967 is as 90 to 100, within 2.
  - `test_primes_stripes_are_where_they_were_measured`: both edges of both stripes at .1 and .2, at rows 14 and 42, within 1.5 pixels.
  - `test_prime_rolls_only_a_down_alone`: `pick` gives the roll for "3rd Down", and the stripes for a distance, goal to go and "2-PT TRY".
- [x] **Step 2: Run them.** Expected: they fail.
- [x] **Step 3: Implement** both. The new texts of CBS with their letters closer are drawn once each for a few spreads and kept, as drawing one in every step may be too slow.
- [x] **Step 4: Run** `uv run pytest --no-cov tests/unit/scorebug/test_changes.py`. Expected: pass.
- [x] **Step 5: Commit:** `scorebug: CBS and Prime wipe a new down in`

### Task 5: The ball goes to the other team

**Files:** `src/athc/scorebug/changes.py`, `tests/unit/scorebug/test_changes.py`, `tests/unit/scorebug/test_bar_overlay.py`

**Interfaces, consumed:** `draw_closed`.

- [x] **Step 1: Write the failing tests:**
  - `test_the_new_team_has_its_color_with_the_new_text`: for `cbs`, `espn` and both Primes, the seam, the box and the stripes; no pixel of the box has the old team's color from `gone` on.
  - `test_foxs_box_closes_on_one_side_and_opens_on_the_other`: both ends of the color and the white at .2 and .4, for both directions; at .567 there is no box; at .934 the new one is as the old was at .2, backward.
  - `test_nbcs_strip_goes_out_and_the_other_comes_with_a_flash`: opacity and light at .2, .4 and .534.
  - `test_the_arrow_fades_over`: `netflix`, `world`: half there at .05, gone at .1, the other one full at `gone` + .25.
  - `test_espns_triangle_changes_sides_with_the_box`: at .216 on the old side, at .218 on the new one.
  - `test_nobody_has_the_ball`: None before, after, and both, for every style.
  - In the overlay, `test_the_ball_goes_over_and_back`: ends as a bar drawn new, for every style.
- [x] **Step 2: Run them.** Expected: they fail.
- [x] **Step 3: Implement.**
- [x] **Step 4: Run** both test files. Expected: pass.
- [x] **Step 5: Commit:** `scorebug: the down goes over to the other team as on TV`

### Task 6: Logos and banners before a kick

**Files:** `src/athc/scorebug/changes.py`, `src/athc/scorebug/bars.py` (the banner's words at another size and place), `tests/unit/scorebug/test_changes.py`

- [x] **Step 1: Write the failing tests:**
  - `test_espns_logo_fades_in_over_the_text`: logo, color and text at .1.
  - `test_netflix_is_written_letter_by_letter`: at .69, .92 and 1.43 there are 2, 4 and 7 letters, in the middle of their place within 2 pixels.
  - `test_primes_banner_shrinks_into_its_place`: the words' height at .3 is 1.8 times and at .934 once theirs; both Primes, each with its own words.
  - `test_fox_and_nbc_close_the_box_before_a_kick`, and open it for the next down.
  - `test_from_a_logo_to_a_down_is_the_usual_change`: every style with a logo; also to and from a two-point play.
  - `test_the_week_and_the_league_slide`: both World styles.
- [x] **Step 2: Run them.** Expected: they fail.
- [x] **Step 3: Implement.** The letters of NETFLIX come from its own picture, cut at its empty columns.
- [x] **Step 4: Run** `uv run pytest --no-cov tests/unit/scorebug/test_changes.py`. Expected: pass.
- [x] **Step 5: Commit:** `scorebug: logos and banners come in as on TV`

### Task 7: The distance within 1.5 seconds on a third down

**Files:** `src/athc/scorebug/scorebug.py` (`_is_down_alone`, `DOWN_ALONE_FOR`), `src/athc/scorebug/overlay.py`, `src/athc/scorebug/bar_overlay.py`, `tests/unit/scorebug/test_app.py`

**Interfaces, produced:** `alone_for: float`, a property of both overlays: the seconds from the change to a lone third down until its distance is to come. `Overlay`: 1.0. `BarOverlay`: 1.5 less the `readable` of the change from the down alone to its distance.

- [x] **Step 1: Write the failing tests:**
  - `test_the_distance_can_be_read_within_a_second_and_a_half`: for every bar style, run the real `BarOverlay` on a test clock in steps of 15 ms from "2nd & 7" to "3rd & 5": the distance is at `readable` no later than 1.53 seconds after the change began, and "3RD DOWN" was readable before.
  - Change `test_a_new_third_down_comes_alone_for_a_moment` to the approved limit: the time starts with the new down, or once the score is fully there if it was away; `see()` gives the distance at `alone_for` + 0.01 and the down alone at `alone_for` - 0.01.
  - The plain text style: 1.0 second, as today.
- [x] **Step 2: Run them:** `uv run pytest --no-cov tests/unit/scorebug/test_app.py -k "third_down or second_and_a_half or alone"`. Expected: they fail.
- [x] **Step 3: Implement.** Take out `is_changing` if nothing uses it any more.
- [x] **Step 4: Run them again.** Expected: pass.
- [x] **Step 5: Commit:** `scorebug: third down's distance comes within 1.5 seconds`

### Task 8: Next to the real ones, and the docs

- [x] **Step 1: Compare.** With a script in your scratch folder, draw each change with the teams, texts and size of the real frames (plate width, `modern` logos) and lay it frame by frame under them. Changes to compare: `cbs_1504.4`, `cbs_1573.5`, `cbs_2010.5`; `fox_1595.3`, `fox_1561.1`; `nbc_1524.8`, `nbc_1597.5`, `nbc_1633.5`, `nbc_1733.1`; `prime_1792.4`, `prime_1621.5`, `prime_1911.7`, `prime_2103.1`; `espn_1635.7`, `espn_2338.9`; `nflx_182.0`, `nflx_263.0`, `nflx2_543.6`; `world_91.2`.
- [x] **Step 2: Correct what is off,** in the tables or the drawing, until places are within 2 pixels, times within 1/30 second and the box's brightness within 5 %. A test that pins a corrected number follows the frames. Note in the report what stays off and why.
- [x] **Step 3: Make the owner's pictures:** one sheet (real above ours) and one clip of ours at real speed for each bar, in `<scratchpad 508688467105>\result\`. Look at each one yourself.
- [x] **Step 4: Docs.** `docs/design/scorebug.md`: read it end to end; replace the paragraph on the fade of the down's box and the lone third down, and say how a change is measured for a new network. `TODO.md`: one ticked line at the top. The other project files where affected.
- [x] **Step 5: Final checks, once, after the last edit, review fixes included,** one command per call: `uv run pytest --no-cov tests/unit/scorebug/test_bars.py`, the same for `test_changes.py`, `test_bar_overlay.py` and `test_app.py`, then `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`.
- [x] **Step 6: Commit:** `Docs: how each network changes its down`
