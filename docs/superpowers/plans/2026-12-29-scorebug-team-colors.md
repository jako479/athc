# Team Colors in One Place Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The scorebug works out each team's three color pairs from four source lists typed
into the code, the sheet is drawn from the code, and the little programs that draw the
pictures in `docs/images` are kept in `tools` with the pictures they read.

**Architecture:** `src/athc/scorebug/teams.py` holds four `dict[str, Pair]` constants and one
rule that picks a team's `pnfl`, `classic` and `modern` pair from them. `tools/scorebug/` holds the
drawing programs as they are, and `redraw.py`, which starts them with the project's paths.
The tools move first and must draw the committed pictures before any color changes.

**Tech Stack:** Python 3.13, Pillow, numpy, opencv-python, pytest, ruff, pyright. No new
dependency.

**Spec:** `docs/superpowers/specs/2026-12-29-scorebug-team-colors-design.md`. Read it
first: its table "The four sources" is the data of Task 3.

## Global Constraints

- Work in `<worktree docs-pictures>`,
  on the branch `worktree-docs-pictures`. Never merge, never touch `main`.
- The programs in `tools` are little tools, not the scorebug's code. They get no tests,
  and ruff and pyright skip the folder. Do not tidy them and do not change what they draw
  or how: only their paths change, and `team_colors.py` as Task 4 says.
- Every text file, `.py` and `.md` included, is UTF-8 with CRLF line endings and a final
  newline, without a BOM. Check each file before you leave it.
- Commit messages are one short line of about 60 characters, no body, no trailer, and name
  no AI tool.
- Never run all tests. Before the last task, run only the tests of the code just changed,
  with `uv run pytest --no-cov <file>`. Ruff, the formatter and pyright run once, in
  Task 7. Run nothing as a baseline before you have changed anything.
- Expected values in existing tests change only where a task says so. Any other failing
  test means the code is wrong: stop and report it.
- CBS's colors keep their values. Nothing draws with an alternate. Washington's colors on
  screen do not change.
- Ruff formats at 88 columns with double quotes. In `src` and `tests`: full type hints,
  `pathlib.Path`, comments that say why.
- Play no sound.

## Review Focus

- **A team name that no list has:** the gray `UNKNOWN_COLOR` for all three pairs, not a
  `KeyError`.
- **A team that the older lists know by its former name:** the Commanders get the
  Redskins' pairs there.
- **A team that a video's title puts in a city without one:** it still gets its own pairs.
- **A team without a modern logo in its city:** the St. Louis Rams keep taking their
  classic pair with the modern logos.
- **A helmet color that is black:** the Lions' now is, and FOX's strip must not turn
  black behind it.

Each has its test in Task 3.

## Files

| File | What it is |
| --- | --- |
| `src/athc/scorebug/teams.py` | `Pair`, the four source lists, `CBS_COLORS`, the rule, `Team`, `find_team` |
| `src/athc/scorebug/bars.py` | `Bar.has_own_colors`, `team_color` |
| `tools/scorebug/redraw.py` | Starts every tool that shows our colors, with the project's paths |
| `tools/scorebug/team_colors.py` | Draws `team-colors.png` from the code |
| `tools/scorebug/league_colors.py` | Lists a league file's uniform colors and the pair taken from them |
| the other `tools/scorebug/*.py` | The drawing programs, as they are |
| `tools/scorebug/inputs/` | The pictures the tools read |
| `docs/design/scorebug-team-colors.md` | What to do when a color changes |

The folders that the programs and pictures are in today, named as in the spec:

| Short | Folder |
| --- | --- |
| R | `<scratchpad 981431028568>\docs-redraw` |
| T | `<scratchpad 981431028568>\team-colors` |
| X1 | `<scratchpad 1dcbd495>` |
| X2 | `<scratchpad 426173016655>` |
| X3 | `<scratchpad 903898277233>` |
| S | `<results 1dcbd495>` |

---

### Task 1: Bring the programs and their pictures into the project

Nothing is edited here. The temporary folders can be cleared at any time, so this is
committed before anything else.

**Files:**
- Create: `tools/scorebug/*.py`, `tools/scorebug/inputs/**`

- [ ] **Step 1: Copy the programs as they are**

| From | To |
| --- | --- |
| `T\chart24.py` | `tools/scorebug/team_colors.py` |
| `T\league_teams.py` | `tools/scorebug/league_colors.py` |
| `R\new\teamsall.py` | `tools/scorebug/score_teams.py` |
| `R\new\documents_nd.py` | `tools/scorebug/network_documents.py` |
| `R\new\possession2.py` | `tools/scorebug/score_possession.py` |
| `R\new\playclock.py` | `tools/scorebug/score_play_clock.py` |
| `R\new\styles.py` | `tools/scorebug/score_styles.py` |
| `R\A\plaintext.py` | `tools/scorebug/plaintext.py` |
| `R\new\to_jpg_compare.py` | `tools/scorebug/to_jpg.py` |
| `X1\nfl.py` | `tools/scorebug/nfl_score_styles.py` |
| `X3\gud.py` | `tools/scorebug/uniforms_1998.py` |

`plaintext.py` keeps its name, as `score_styles.py` imports it by that name.

- [ ] **Step 2: Copy the pictures they read**

The folders keep the shape the programs expect, so that the programs need no change.

| From | To | Files |
| --- | --- | --- |
| `X1\nets\real\*` | `tools/scorebug/inputs/nets/real/` | 235 |
| `X1\nbc\field.png` | `tools/scorebug/inputs/nbc/field.png` | 1 |
| `X2\overtime\real\*` | `tools/scorebug/inputs/overtime/real/` | 12 |
| `X2\nodown\real\*` | `tools/scorebug/inputs/nodown/real/` | 45 |
| `X2\nodown\versus-top.png` | `tools/scorebug/inputs/nodown/versus-top.png` | 1 |
| `R\A\field.png` | `tools/scorebug/inputs/field.png` | 1 |
| the seven screenshots that `X1\nfl.py` names, in `S` | `tools/scorebug/inputs/nfl-score-styles/` | 7 |

- [ ] **Step 3: Check the copies**

Count the files in the target folders: 235, 12, 45 and 7. Compare the SHA256 of every
copied file with its source. Expected: all equal, 302 pictures and 11 programs.

- [ ] **Step 4: Commit**

```powershell
git add tools
git commit -m "tools: the drawing programs and the pictures they read"
```

---

### Task 2: One command that draws the pictures from the project

`tools/scorebug/team_colors.py` and `tools/scorebug/league_colors.py` are left alone here: Tasks 4 and 5
rewrite them.

**Files:**
- Create: `tools/scorebug/redraw.py`
- Modify: `pyproject.toml`; a tool only where a temporary path is written into it

**Interfaces:**
- Produces: `uv run python tools/scorebug/redraw.py` draws every picture that shows our colors and
  puts it into `docs/images`. `uv run python tools/scorebug/redraw.py <tool>` draws that tool's
  alone, by the name of its file without `.py`.

- [ ] **Step 1: Keep ruff out of `tools`**

In `pyproject.toml`, under `[tool.ruff]`: `extend-exclude = ["tools"]`. Pyright already
looks at `src` and `tests` only.

- [ ] **Step 2: Write `tools/scorebug/redraw.py`**

It works out the project's folder from its own file, `Path(__file__).resolve().parents[1]`,
so it runs from any folder. It starts each tool as its own process, with
`sys.executable`, and with the arguments it was run with on 2026-12-29, pointed at
`tools/scorebug/inputs`. `IN` below is `tools/scorebug/inputs`, and `WORK` a temporary folder.

| Tool | Arguments |
| --- | --- |
| `score_teams.py` | `<network> WORK\score-teams-<network>.png IN\field.png`, once for each of its seven networks |
| `network_documents.py` | `IN\nets IN\overtime\real IN\nodown\real WORK` |
| `network_documents.py` | the same four, then `versus IN\nodown\versus-top.png` |
| `score_possession.py` | `WORK` |
| `score_play_clock.py` | `WORK` |
| `score_styles.py` | `tools WORK` |
| `to_jpg.py` | `WORK WORK\jpg docs\images WORK\diff` |

Then it copies each finished picture into `docs/images` under its committed name: the
JPGs of `to_jpg.py`, the networks' documents into `2026/`, and `score-styles.png`. Read
each program's own notes and its last lines for the names it writes.

- [ ] **Step 3: Point the two other tools at the project**

`nfl_score_styles.py` has the seven screenshots' paths written into it: they become
`tools/scorebug/inputs/nfl-score-styles/`, worked out from the file's own place.
`uniforms_1998.py` needs no change. Neither is part of `redraw.py`.

- [ ] **Step 4: See that every picture comes out as the committed one**

Run: `uv run python tools/scorebug/redraw.py`, then `git status --short docs/images`
Expected: no line. A picture that comes out different means something other than a path
changed: find it and undo it, never commit the picture.

Run `nfl_score_styles.py` and `uniforms_1998.py` so that they write into a scratch folder,
not into `docs/images`. They were last drawn by older code and may differ. Report whether
each equals the committed file, and leave the committed pictures alone.

- [ ] **Step 5: Commit**

```powershell
git add tools pyproject.toml
git commit -m "tools: one command draws the pictures from the project"
```

---

### Task 3: The four sources and the rule

**Files:**
- Modify: `src/athc/scorebug/teams.py`, `src/athc/scorebug/bars.py`, `tests/unit/scorebug/test_teams.py`,
  `tests/unit/scorebug/test_bars.py`, and `tools/scorebug/score_teams.py` for the one name it uses

**Interfaces:**
- Produces, in `athc.scorebug.teams`:
  - `class Pair(NamedTuple)` with `primary: Color` and `alternate: Color`
  - `FBPRO_COLORS`, `PNFL_COLORS`, `NFL_CLASSIC_COLORS`, `NFL_MODERN_COLORS`, each a
    `dict[str, Pair]` with 30, 18, 31 and 32 teams, the spec's table "The four sources"
    cell for cell, each team under the row's name in small letters
  - `CBS_COLORS: dict[str, Color]`, today's `ALTERNATE_COLORS` under its new name
  - `FORMER_NAMES = {"commanders": "redskins"}`
  - `Team` with `pnfl: Pair`, `classic: Pair`, `modern: Pair` and `cbs_color: Color` in
    place of `game_color`, `classic_color`, `modern_color` and `alternate_color`
- Produces, in `athc.scorebug.bars`: `Bar.has_own_colors` in place of `has_alternate_colors`.
  `team_color` keeps its signature and returns a pair's `primary`.
- Removed: `GAME_COLORS`, `CLASSIC_COLORS`, `MODERN_COLORS`, `ALTERNATE_COLORS`.

The rule, in `find_team`. A team takes the first list that has it, under its own name or
its former one:

| Pair | Lists, in this order |
| --- | --- |
| `pnfl` | `PNFL_COLORS`, `FBPRO_COLORS`, `NFL_CLASSIC_COLORS`, `NFL_MODERN_COLORS` |
| `classic` | `NFL_CLASSIC_COLORS`, `NFL_MODERN_COLORS` |
| `modern` | `NFL_MODERN_COLORS`, `NFL_CLASSIC_COLORS` |

- [ ] **Step 1: Write the failing tests in `tests/unit/scorebug/test_teams.py`**

They replace `test_a_team_has_three_colors`,
`test_a_renamed_team_has_its_former_colors_but_for_today` and
`test_an_unlisted_team_has_a_plain_color`. The Titans no longer take the Oilers' colors:
that is the approved change.

```python
@pytest.mark.parametrize(
    ("city", "name", "pnfl", "classic", "modern"),
    [
        ("Miami", "dolphins", PNFL_COLORS, NFL_CLASSIC_COLORS, NFL_MODERN_COLORS),
        # Not in the league: the game's own colors of 1998.
        ("Buffalo", "bills", FBPRO_COLORS, NFL_CLASSIC_COLORS, NFL_MODERN_COLORS),
        # In neither game file.
        (
            "Cleveland",
            "browns",
            NFL_CLASSIC_COLORS,
            NFL_CLASSIC_COLORS,
            NFL_MODERN_COLORS,
        ),
        # There was no such team in 1998.
        ("Houston", "texans", NFL_MODERN_COLORS, NFL_MODERN_COLORS, NFL_MODERN_COLORS),
        (
            "Tennessee",
            "titans",
            NFL_MODERN_COLORS,
            NFL_MODERN_COLORS,
            NFL_MODERN_COLORS,
        ),
        # Nor is there today.
        ("Houston", "oilers", FBPRO_COLORS, NFL_CLASSIC_COLORS, NFL_CLASSIC_COLORS),
        ("Washington", "redskins", PNFL_COLORS, NFL_CLASSIC_COLORS, NFL_CLASSIC_COLORS),
        # A team in a city without one.
        ("Toledo", "bears", FBPRO_COLORS, NFL_CLASSIC_COLORS, NFL_MODERN_COLORS),
    ],
)
def test_a_team_has_three_pairs(city, name, pnfl, classic, modern):
    team = find_team(city, name)
    assert team.pnfl == pnfl[name]
    assert team.classic == classic[name]
    assert team.modern == modern[name]


def test_the_commanders_have_the_redskins_older_colors():
    team = find_team("Washington", "commanders")
    assert team.pnfl == PNFL_COLORS["redskins"]
    assert team.classic == NFL_CLASSIC_COLORS["redskins"]
    assert team.modern == NFL_MODERN_COLORS["commanders"]


def test_the_colors_that_were_decided():
    assert find_team("New York").pnfl == Pair((0, 0, 174), (0, 0, 101))
    assert find_team("Detroit").pnfl == Pair((0, 0, 0), (0, 121, 186))
    assert find_team("Chicago", "bears").pnfl == Pair((0, 0, 61), (202, 81, 0))
    assert find_team("Houston").pnfl == Pair((81, 162, 255), (182, 0, 0))
    assert find_team("Tennessee").classic == Pair((68, 149, 210), (12, 35, 64))


def test_an_unlisted_team_has_a_plain_color():
    team = find_team("Toledo")
    colors = {*team.pnfl, *team.classic, *team.modern}
    assert colors == {UNKNOWN_COLOR} == {team.cbs_color}
```

`test_every_nfl_team_has_a_city` keeps its meaning under the new names:

```python
    assert playing == set(CBS_COLORS)
    assert playing == set(NFL_CLASSIC_COLORS) | set(NFL_MODERN_COLORS)
    assert len(NFL_MODERN_COLORS) == 32
    assert len(NFL_CLASSIC_COLORS) == 31
    assert len(FBPRO_COLORS) == 30
    # The teams of this league.
    assert len(PNFL_COLORS) == 18
    assert set(PNFL_COLORS) < set(FBPRO_COLORS) < set(NFL_CLASSIC_COLORS)
```

In `test_every_team_has_a_picture_of_every_kind`: `team.cbs_color == CBS_COLORS[name]`.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest --no-cov tests/unit/scorebug/test_teams.py`
Expected: FAIL on the import of the new names.

- [ ] **Step 3: Change `teams.py` and `bars.py`**

Type the four lists in from the spec's table. An empty cell means the team is not in that
list. `_pick_color` becomes the rule for pairs and gives
`Pair(UNKNOWN_COLOR, UNKNOWN_COLOR)` to a team that no list has. Put a comment right above
the four lists: a color change follows `docs/design/scorebug-team-colors.md`.

- [ ] **Step 4: Follow the new names in `tests/unit/scorebug/test_bars.py` and in `tools/scorebug/score_teams.py`**

- `test_prime_writes_the_down_in_the_team_color_of_its_logo`: the three lists are
  `PNFL_COLORS`, `NFL_CLASSIC_COLORS` and `NFL_MODERN_COLORS`, and the color is the pair's
  `primary`.
- `test_no_team_is_black_behind_the_bar` and `test_an_arrow_is_always_light`: every
  primary of the four lists, and for the arrow `CBS_COLORS` as before.
- `test_the_smallest_logos_get_larger`: `NFL_MODERN_COLORS`.
- The test of the Rams' logo: `rams.classic.primary` and `rams.modern.primary`.
- `tools/scorebug/score_teams.py`: `CBS_COLORS` where it has `ALTERNATE_COLORS`, nothing else.

- [ ] **Step 5: Run the tests**

Run: `uv run pytest --no-cov tests/unit/scorebug/test_teams.py tests/unit/scorebug/test_bars.py tests/unit/scorebug/test_bar_overlay.py`
Expected: PASS. A test that fails on a helmet color of the Bears, Bills, Buccaneers,
Chiefs, Colts, Cowboys, Giants, Jets, Lions, Oilers, Panthers, Rams, Saints, Seahawks or
Titans, or on the Titans' color with the 1998 logos, gets the new color from the lists.
Any other failure: stop and report.

- [ ] **Step 6: Commit**

```powershell
git add src tests tools
git commit -m "scorebug: team colors worked out from four sources"
```

---

### Task 4: The sheet from the code

**Files:**
- Modify: `tools/scorebug/team_colors.py`, `tools/scorebug/redraw.py`

**Interfaces:**
- Consumes: the four lists, `FORMER_NAMES`, `find_team` and `Pair` of Task 3.
- Produces: `uv run python tools/scorebug/team_colors.py` writes `docs/images/scorebug/team-colors.png`,
  worked out from the file's own place, without arguments. `redraw.py` starts it first.

- [ ] **Step 1: Take the sheet's colors from the code**

Keep the drawing as it is: the title, the key, the headings, the cell and its numbers, the
33 rows of the 32 teams of today and the Oilers, the line "Redskins in the game" under the
Commanders. Take every color from the code:

- The four groups at the left from the four lists. The Commanders' row shows the Redskins'
  pairs in the three older groups, through `FORMER_NAMES`.
- The Score bug group from `find_team`: its `pnfl`, `classic` and `modern` pair.

Take out what reads league files, the typed-in `CLASSIC` and `SECOND`, the command-line
arguments and the `.json` file. `read_league` and `other_color` are for Task 5.

- [ ] **Step 2: See that the sheet is the committed one**

Run: `uv run python tools/scorebug/team_colors.py`, then
`git status --short docs/images/scorebug/team-colors.png`
Expected: no line. None of its colors change, so the file must be the same.

- [ ] **Step 3: Commit**

```powershell
git add tools
git commit -m "tools: the color sheet drawn from the code"
```

---

### Task 5: The colors in a league file

**Files:**
- Modify: `tools/scorebug/league_colors.py`

**Interfaces:**
- Produces: `uv run python tools/scorebug/league_colors.py "<file.lge>"` prints, for each team in
  the file, its primary, its alternate with the part that is from, and its uniform colors.

- [ ] **Step 1: Write the tool**

Take `read_league` and `other_color` from the first version of `tools/scorebug/team_colors.py` in
git, as they are, but for the team's name: it is the nickname as the file has it, in small
letters, not mapped to a team of today. The pair: the primary is `jersey`, the alternate
what `other_color` gives.

- [ ] **Step 2: Run it on the league's file**

Run: `uv run python tools/scorebug/league_colors.py "E:\SIERRA\FbPro98\PNFL.lge"`
Expected: 18 teams, each with the pair that `PNFL_COLORS` has for it.

- [ ] **Step 3: Commit**

```powershell
git add tools
git commit -m "tools: list the colors in a league file"
```

---

### Task 6: The documents

**Files:**
- Create: `docs/design/scorebug-team-colors.md`
- Modify: `docs/design/scorebug.md`, `docs/design/scorebug-new-season.md`, `AGENTS.md`, `README.md`,
  `TODO.md`

- [ ] **Step 1: Write `docs/design/scorebug-team-colors.md`**

Its text is in the spec, under "What to do when a color changes", word for word, without
the quote marks at the start of each line.

- [ ] **Step 2: Update the others**

- `docs/design/scorebug.md`: the paragraph "Every team has three colors" says where the
  three pairs come from, by the rule, and points to `docs/design/scorebug-team-colors.md`. The line "The
  pictures themselves are the network's own and never go into this repository" is made to
  fit: the ones the tools read are in `tools/scorebug/inputs`.
- `docs/design/scorebug-new-season.md`: step 3, item 2, points to `docs/design/scorebug-team-colors.md` in place of its own
  rule. Step 5's table gets a third column, the command that draws each picture, and says
  first that `uv run python tools/scorebug/redraw.py` draws all that show our colors.
- `AGENTS.md`, under "Docs": one line, that a change of a team's color follows
  `docs/design/scorebug-team-colors.md`, and one, that `tools` holds little helper programs, without
  tests, lint or type check.
- `README.md`, `TODO.md`: only where they name what changed here. Read both end to end.

- [ ] **Step 3: Check the line endings and commit**

Every file touched has CRLF, no bare LF, and a final newline.

```powershell
git add docs AGENTS.md README.md TODO.md
git commit -m "Docs: where team colors are, and what to do when one changes"
```

---

### Task 7: Redraw and check

- [ ] **Step 1: Redraw the pictures**

Run: `uv run python tools/scorebug/redraw.py`, then `git status --short docs/images`
Expected: `team-colors.png` is not listed. The `score-teams-<network>.jpg` pictures are,
but for CBS's. Any other picture is listed only if it shows a helmet of a team whose color
changed.

- [ ] **Step 2: Look at them**

Open `score-teams-fox.jpg`: the Bears, Bills, Buccaneers, Chiefs, Colts, Cowboys, Giants,
Jets, Lions, Oilers, Panthers, Rams, Saints, Seahawks and Titans have their new color with
the helmets, the Titans with the 1998 logos too, and no other cell changed.

- [ ] **Step 3: Have the branch reviewed**

One fresh reviewer, on Opus at high effort, reads what this plan changed in `src`, `tests`
and the documents, against the spec. The reviewer runs no test, lint or type check. Fix
every finding you agree with, major and minor. If a fix changes a color, redraw again.

- [ ] **Step 4: Run the checks, each once, after the last edit**

```powershell
uv run pytest --no-cov tests/unit/scorebug/test_teams.py tests/unit/scorebug/test_bars.py tests/unit/scorebug/test_bar_overlay.py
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

- [ ] **Step 5: Commit**

```powershell
git add -A
git commit -m "Docs: the pictures redrawn with the new team colors"
```

- [ ] **Step 6: Report**

Say what was built, which pictures changed, and what the two tools of Task 2 that are not
part of `redraw.py` gave. Do not merge.
