# A Field Behind FOX's Bar Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Beside the game's picture, FOX's bar lies on a picture of a real field in place
of the strip in the teams' colors.

**Architecture:** One picture, `bars/fox_ground.png`, ships with the program. `Bar.ground`
names it, and `lay_on_ground` lays it behind the bar at the bar's size. The code that
worked out the strip's colors goes, with the tests of its shades.

**Tech Stack:** Python 3.13, Pillow, numpy, pytest, ruff, pyright. No new dependency.

**Spec:** `docs/superpowers/specs/2026-12-30-scorebug-fox-field-design.md`. Read it first.

## Global Constraints

- Work in `<worktree docs-pictures>`,
  on the branch `worktree-docs-pictures`. Never merge, never touch `main`.
- No test checks a shade or a color. Do not add one.
- The programs in `tools` get no tests, and ruff and pyright skip the folder.
- Every text file, `.py` and `.md` included, is UTF-8 with CRLF line endings and a final
  newline, without a BOM. Check each file before you leave it.
- Commit messages are one short line of about 60 characters, no body, no trailer, and name
  no AI tool.
- Never run all tests. Before the last task, run only the tests of the code just changed,
  with `uv run pytest --no-cov <file>`. Ruff, the formatter and pyright run once, in
  Task 4. Run nothing as a baseline before you have changed anything.
- Tests are removed or changed only where this plan says so. Any other failing test means
  the code is wrong: stop and report it.
- On the picture FOX's bar stays see-through. The tab for the down keeps the primary of the
  team with the ball. No other bar gets a ground. No team's color changes.
- Play no sound.

## Review Focus

- **A bar far smaller or larger than the plate:** the field fills the bar's rows exactly,
  with no see-through row or column left.
- **A picture higher than the bar,** as with the tab of a two-point play: what is above the
  bar's rows stays as it was.
- **Other teams, the other team with the ball, another kind of logo:** the same field.
- **Every other bar:** no ground, and its picture comes back as it went in.
- **The installed program:** the field picture is found among the program's own pictures.

Each has its test in Task 2.

## Files

| File | What it is |
| --- | --- |
| `tools/scorebug/inputs/fox-ground-shot.png` | The field shot as it was taken, 675 by 146 |
| `tools/scorebug/fox_ground.py` | Makes the program's picture from the shot |
| `src/athc/scorebug/images/bars/fox_ground.png` | The field at the size of FOX's plate, 871 by 183 |
| `src/athc/scorebug/bars.py` | `Bar.ground`, `lay_on_ground` |
| `src/athc/scorebug/bar_overlay.py` | Its one call of `lay_on_ground` |
| `tests/unit/scorebug/test_bars.py`, `tests/unit/scorebug/test_bar_overlay.py`, `tests/unit/scorebug/test_teams.py` | The tests |

---

### Task 1: The field picture

**Files:**
- Create: `tools/scorebug/inputs/fox-ground-shot.png`, `tools/scorebug/fox_ground.py`,
  `src/athc/scorebug/images/bars/fox_ground.png`

- [ ] **Step 1: Copy the shot into the project**

From
`<scratchpad 981431028568>\fox-pairs\shot-6-original.png`
to `tools/scorebug/inputs/fox-ground-shot.png`, as it is. That folder can be cleared at any time: if
the file is gone, stop and report.

- [ ] **Step 2: Write `tools/scorebug/fox_ground.py`**

It reads the shot, takes off its top two and bottom two rows, makes the rest as large as
`src/athc/scorebug/images/bars/fox.png` with `Image.Resampling.LANCZOS`, and saves it as an RGB
picture to `src/athc/scorebug/images/bars/fox_ground.png`. It finds both by the place of its
own file. Run as `uv run python tools/scorebug/fox_ground.py`.

- [ ] **Step 3: Run it and check the picture**

Expected: `fox_ground.png` is 871 by 183. Open it: grass, a white line and a blue line
left of the middle, a piece of a painted 0 at the far left.

- [ ] **Step 4: Commit**

```powershell
git add tools src/athc/scorebug/images/bars/fox_ground.png
git commit -m "scorebug: a picture of a field for FOX's bar"
```

---

### Task 2: The field behind the bar

**Files:**
- Modify: `src/athc/scorebug/bars.py`, `src/athc/scorebug/bar_overlay.py`, `tests/unit/scorebug/test_bars.py`,
  `tests/unit/scorebug/test_bar_overlay.py`, `tests/unit/scorebug/test_teams.py`

**Interfaces:**
- Produces, in `athc.scorebug.bars`:
  - `Bar.ground: str | None = None`, the name of a picture among the program's own, as
    `_open` takes it. FOX has `ground="bars/fox_ground.png"`.
  - `lay_on_ground(bar: Bar, picture: np.ndarray) -> np.ndarray`. It gives the picture
    back as it is for a bar without a ground. For one with a ground it returns a copy
    whose last `bar_rows(bar, width)` rows have the field behind the bar, at that width and
    that many rows, and are solid.
- Removed: `ground_color`, `_draw_ground`, `GROUND_DARKER`, `GROUND_DARK`, `GROUND_LIFT`,
  `GROUND_TOP`, `GROUND_BOTTOM`.

- [ ] **Step 1: Take out the tests of a look**

In `tests/unit/scorebug/test_bars.py`:
`test_fox_has_a_strip_behind_it_from_one_team_to_the_other`,
`test_each_side_of_the_strip_has_only_its_own_color`,
`test_the_strip_gets_darker_from_its_top_to_its_bottom`,
`test_the_strip_is_never_lighter_than_a_color_can_be`,
`test_the_strip_is_the_same_whoever_has_the_ball`,
`test_the_strip_has_the_colors_that_go_with_the_logos`,
`test_how_dark_a_color_is_behind_the_bar`, `test_no_team_is_black_behind_the_bar` and
`test_only_fox_has_a_strip`.

In `tests/unit/scorebug/test_teams.py`: `test_the_colors_that_were_decided`.

Take out the imports and helpers that nothing else uses after that.

- [ ] **Step 2: Write the failing tests in `tests/unit/scorebug/test_bars.py`**

```python
@pytest.mark.parametrize("width", [100, 243, 485, 1232])
def test_fox_has_a_field_behind_it(width):
    plain = np.asarray(draw_bar(BARS["fox"], FULL, width))
    before = plain.copy()
    laid = lay_on_ground(BARS["fox"], plain)
    assert laid.shape == plain.shape
    assert (laid[..., 3] == 255).all()
    # It only shows where the bar does not, and the bar itself stays as it was.
    solid = plain[..., 3] == 255
    assert (laid[solid] == plain[solid]).all()
    assert (plain == before).all()


def test_the_field_only_lies_behind_the_bar_itself():
    rows = bar_rows(BARS["fox"], WIDTH)
    # Higher than the bar, as with the tab of a two-point play.
    tall = np.zeros((rows + 20, WIDTH, 4), np.uint8)
    laid = lay_on_ground(BARS["fox"], tall)
    assert (laid[:20] == 0).all()
    assert (laid[20:, :, 3] == 255).all()


def test_the_field_is_the_same_for_every_game():
    other = dataclasses.replace(
        FULL, away_name="Denver", home_name="Minnesota", away_has_ball=False
    )
    bars_drawn = [
        np.asarray(draw_bar(BARS["fox"], display, WIDTH, art))
        for display in (FULL, other)
        for art in ARTS
    ]
    # Where none of them covers it.
    free = np.all([drawn[..., 3] == 0 for drawn in bars_drawn], axis=0)
    assert free.any()
    fields = [lay_on_ground(BARS["fox"], drawn)[free] for drawn in bars_drawn]
    assert all(np.array_equal(field, fields[0]) for field in fields)


def test_the_field_is_as_large_as_foxs_plate():
    assert _open("bars/fox_ground.png").size == _open("bars/fox.png").size


@pytest.mark.parametrize("style", set(BARS) - {"fox"})
def test_only_fox_has_a_ground(style):
    assert BARS[style].ground is None
    plain = np.asarray(draw_bar(BARS[style], FULL, WIDTH))
    assert lay_on_ground(BARS[style], plain) is plain
```

- [ ] **Step 3: Follow the new ground in `tests/unit/scorebug/test_bar_overlay.py`**

The three tests keep what they check; only what they compare with changes.

- `test_fox_has_its_strip_only_beside_the_picture`: the loop over the two corners' colors
  goes. The last line becomes
  `assert np.array_equal(strip, lay_on_ground(BARS["fox"], plain))`.
- `test_fox_keeps_its_strip_with_every_new_down`: in place of the team's light color at
  the corner, every picture has the field's corner:
  `field = lay_on_ground(BARS["fox"], np.zeros_like(seen[0]))` and
  `assert all((picture[0, 0] == field[0, 0]).all() for picture in seen)`. `wanted` is
  `lay_on_ground(BARS["fox"], changing("fox", FIRST, SECOND, 0.1))`.
- `test_foxs_strip_stays_while_the_ball_goes_over`: both calls of `lay_on_ground` lose
  their last two arguments. Its comment "Both teams' colors" says the field instead.

- [ ] **Step 4: Run them to see them fail**

Run: `uv run pytest --no-cov tests/unit/scorebug/test_bars.py tests/unit/scorebug/test_bar_overlay.py`
Expected: FAIL, as `lay_on_ground` still takes four arguments and FOX has no picture.

- [ ] **Step 5: Change `bars.py` and `bar_overlay.py`**

The field is opened with `_open`, made the bar's size once for a width and kept, as the
strip was. `bar_overlay.py` calls `lay_on_ground(self.bar, picture)`. The comment on
`Bar.ground` says what it is now.

- [ ] **Step 6: Run the tests**

Run: `uv run pytest --no-cov tests/unit/scorebug/test_bars.py tests/unit/scorebug/test_bar_overlay.py tests/unit/scorebug/test_teams.py`
Expected: PASS.

- [ ] **Step 7: Commit**

```powershell
git add src tests
git commit -m "scorebug: FOX lies on a field beside the picture"
```

---

### Task 3: The documents and the pictures

**Files:**
- Modify: `docs/design/scorebug.md`, `docs/design/scorebug-new-season.md`, `TODO.md`, `README.md`, and any
  picture in `docs/images` that comes out different

- [ ] **Step 1: Update the documents**

- `docs/design/scorebug.md`: the five lines from "FOX's bar has no ground of its own" to
  "No other style has a strip." say instead that it lies there on a picture of a real
  field, as large as the bar and the same for every game, and that no other style has one.
- `docs/design/scorebug-new-season.md`: step 2, item 7, says that a bar without a ground of its own, such
  as FOX's, needs a picture of a field, made with `uv run python tools/scorebug/fox_ground.py` from
  a shot of an empty field.
- `TODO.md`, `README.md`: only where they name what changed here. Read both end to end.

- [ ] **Step 2: Redraw the pictures**

Run: `uv run python tools/scorebug/redraw.py`, then `git status --short docs/images`
Expected: only pictures that show FOX beside the game's picture are listed, if there are
any. Open each one that is listed.

- [ ] **Step 3: Check the line endings and commit**

Every file touched has CRLF, no bare LF, and a final newline.

```powershell
git add docs TODO.md README.md
git commit -m "Docs: FOX lies on a field beside the picture"
```

---

### Task 4: Review and check

- [ ] **Step 1: Have the change reviewed**

One fresh reviewer, on Opus at high effort, reads what this plan changed in `src`, `tests`
and the documents, against the spec. The reviewer runs no test, lint or type check. Fix
every finding you agree with, major and minor.

- [ ] **Step 2: Run the checks, each once, after the last edit**

```powershell
uv run pytest --no-cov tests/unit/scorebug/test_bars.py tests/unit/scorebug/test_bar_overlay.py tests/unit/scorebug/test_teams.py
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

Expected: all pass. If one fails, fix the cause and run only that one again.

- [ ] **Step 3: Commit and report**

Commit what the review and the checks changed. Say what was built, which pictures changed,
the output of each check, and what the reviewer found. Do not merge.
