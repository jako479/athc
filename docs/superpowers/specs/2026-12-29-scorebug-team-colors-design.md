# Team colors in one place

## Why

- The sheet `docs/images/scorebug/team-colors.png` now says which colors the scorebug must use, in
  its Score bug group. The code still has older ones.
- The sheet's three groups on the right come from its four on the left. Nothing in the code
  says so: it has one color per team in three lists, no alternates, and none of the colors
  of the league that came with the game.
- The programs that draw the pictures in `docs/images` are only in temporary folders, which
  a restart can clear.
- Nothing says what to redo when a team's color changes.

## What this does

1. The four groups on the left of the sheet are typed into the code, once.
2. The code works out the scorebug's three pairs from them by one rule: the PNFL pair for
   the helmets, the Classic pair for the 1998 logos, the Modern pair for the modern logos.
3. The sheet is drawn from the code, all seven groups, so the sheet and the scorebug cannot
   disagree.
4. The drawing programs move into a `tools` folder in the project, with the pictures they
   read, and are kept in git.
5. One short document, `docs/design/scorebug-team-colors.md`, says what to do when a color changes.

## What it leaves alone

- CBS keeps its own list of colors.
- Nothing draws with an alternate yet. The alternates are stored for whatever needs one
  later, such as FOX's strip.
- Washington is as it is today: the Commanders take the Redskins' colors where they have
  none of their own.
- Where the sheet's colors come from stays as it is, NFL Modern included.
- The scorebug reads no file for its colors.

## Approaches

| | Approach | For | Against |
| --- | --- | --- | --- |
| 1 | **Picked.** The four sources typed into the code, a rule that works out the three, and the sheet drawn from the code | It follows where the colors really come from. Each color is typed once, and a change is made in its source | The code holds source colors that it does not draw directly |
| 2 | The three typed into the code, the four kept only in the tool that draws the sheet | The code holds only what it uses | The three are copied by hand from the four, and nothing ties them together |
| 3 | A text file of colors that the scorebug and the sheet both read | A color changes without touching code | Loading it, shipping it and handling a bad file, for colors that change about once a season |

## The colors in the code

`src/athc/scorebug/teams.py` gets one constant for each source, a pair for each team:

```python
class Pair(NamedTuple):
    primary: Color
    alternate: Color


# The NFL league that came with the game, NFLPI97.LGE.
FBPRO_COLORS: dict[str, Pair] = {
    "49ers": Pair((162, 0, 0), (162, 121, 0)),
    ...
}
# Our league's file, PNFL.lge.
PNFL_COLORS: dict[str, Pair] = {...}
# The 1998 uniforms.
NFL_CLASSIC_COLORS: dict[str, Pair] = {...}
# The teams' official colors today.
NFL_MODERN_COLORS: dict[str, Pair] = {...}
```

The rule, for each of the scorebug's three pairs:

| Pair | Shown with | Takes the first of these that has the team |
| --- | --- | --- |
| PNFL | the helmets | `PNFL_COLORS`, `FBPRO_COLORS`, `NFL_CLASSIC_COLORS`, `NFL_MODERN_COLORS` |
| Classic | the 1998 logos | `NFL_CLASSIC_COLORS`, `NFL_MODERN_COLORS` |
| Modern | the modern logos | `NFL_MODERN_COLORS`, `NFL_CLASSIC_COLORS` |

- A `Team` carries its three pairs, `pnfl`, `classic` and `modern`, in place of its three
  colors. `team_color` returns the primary of the pair for the logo that is shown, as
  today: the St. Louis Rams, who have no modern logo there, keep taking their classic pair.
- `GAME_COLORS`, `CLASSIC_COLORS` and `MODERN_COLORS` go. `_pick_color` becomes the rule.
- Each team is typed in under the name it has in that source: the Redskins and the Oilers
  in the older three, the Commanders and the Titans in NFL Modern.
- `FORMER_NAMES` keeps only the Commanders, who take the Redskins' colors where they have
  none of their own, as today. The Titans no longer take the Oilers'.
- A city without a team keeps the gray `UNKNOWN_COLOR`, for both colors of all three pairs.
- CBS's list is renamed, because "alternate" now means the second color of a pair:
  `ALTERNATE_COLORS` to `CBS_COLORS`, `Team.alternate_color` to `Team.cbs_color`, and
  `Bar.has_alternate_colors` to `Bar.has_own_colors`. Its colors do not change.

### The four sources

These are the sheet's four groups on the left, as committed on 2026-12-29, each team under
the name it has in that source. Each cell is red, green, blue. An empty cell means the
team is not in that source.

| Team | FBPro NFL '98 | Alternate | PNFL 2049 | Alternate | NFL Classic | Secondary | NFL Modern | Secondary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 49ers | 162, 0, 0 | 162, 121, 0 | 255, 0, 0 | 202, 162, 0 | 182, 29, 35 | 185, 151, 91 | 170, 0, 0 | 179, 153, 93 |
| Bears | 0, 0, 61 | 202, 81, 0 |  |  | 3, 24, 47 | 220, 68, 5 | 11, 22, 42 | 200, 56, 3 |
| Bengals | 40, 40, 40 | 202, 81, 0 | 255, 77, 0 | 0, 0, 0 | 0, 0, 0 | 250, 70, 22 | 251, 79, 20 | 0, 0, 0 |
| Bills | 40, 0, 117 | 182, 0, 0 |  |  | 0, 51, 141 | 200, 16, 46 | 0, 51, 141 | 198, 12, 48 |
| Broncos | 0, 0, 65 | 223, 61, 0 | 0, 0, 93 | 223, 61, 0 | 12, 34, 68 | 250, 70, 22 | 252, 76, 2 | 10, 35, 67 |
| Browns |  |  |  |  | 50, 40, 32 | 250, 70, 22 | 49, 29, 0 | 255, 60, 0 |
| Buccaneers | 202, 0, 0 | 0, 0, 0 |  |  | 176, 0, 0 | 105, 97, 88 | 167, 25, 48 | 52, 48, 43 |
| Cardinals | 142, 0, 0 | 255, 255, 255 | 142, 0, 0 | 255, 255, 223 | 174, 0, 36 | 255, 255, 255 | 151, 35, 63 | 0, 0, 0 |
| Chargers | 0, 0, 101 | 255, 202, 0 | 0, 0, 61 | 223, 223, 0 | 12, 34, 68 | 255, 184, 28 | 0, 128, 198 | 255, 194, 14 |
| Chiefs | 182, 0, 0 | 255, 202, 0 |  |  | 193, 9, 22 | 255, 184, 28 | 227, 24, 55 | 255, 184, 28 |
| Colts | 40, 0, 117 | 255, 255, 255 |  |  | 0, 51, 141 | 255, 255, 255 | 1, 51, 105 | 162, 170, 173 |
| Commanders |  |  |  |  |  |  | 90, 20, 20 | 255, 182, 18 |
| Cowboys | 0, 0, 101 | 154, 154, 162 |  |  | 0, 33, 71 | 134, 147, 151 | 0, 34, 68 | 134, 147, 151 |
| Dolphins | 0, 101, 101 | 255, 125, 0 | 0, 121, 121 | 255, 121, 0 | 54, 111, 136 | 250, 70, 22 | 0, 142, 151 | 252, 76, 2 |
| Eagles | 0, 61, 0 | 162, 162, 162 | 4, 109, 65 | 142, 146, 150 | 0, 77, 77 | 16, 24, 32 | 0, 72, 81 | 165, 172, 175 |
| Falcons | 40, 40, 40 | 162, 162, 162 | 178, 32, 0 | 0, 0, 0 | 0, 0, 0 | 200, 16, 46 | 167, 25, 48 | 0, 0, 0 |
| Giants | 0, 0, 101 | 182, 0, 0 | 0, 0, 174 | 0, 0, 101 | 8, 13, 141 | 200, 16, 46 | 11, 34, 101 | 167, 25, 48 |
| Jaguars | 0, 89, 81 | 162, 142, 0 | 0, 101, 121 | 162, 142, 0 | 0, 113, 152 | 16, 24, 32 | 0, 103, 120 | 215, 162, 42 |
| Jets | 0, 101, 0 | 255, 255, 255 |  |  | 0, 79, 51 | 255, 255, 255 | 17, 87, 64 | 255, 255, 255 |
| Lions | 0, 40, 142 | 162, 162, 162 | 0, 0, 0 | 0, 121, 186 | 0, 101, 174 | 162, 170, 173 | 0, 118, 182 | 176, 183, 188 |
| Oilers | 81, 162, 255 | 182, 0, 0 |  |  | 90, 158, 226 | 200, 16, 46 |  |  |
| Packers | 0, 81, 0 | 255, 202, 0 | 0, 81, 0 | 255, 202, 0 | 30, 62, 34 | 255, 184, 28 | 32, 55, 49 | 255, 182, 18 |
| Panthers | 40, 40, 40 | 0, 81, 202 |  |  | 0, 0, 0 | 0, 133, 202 | 0, 133, 202 | 16, 24, 32 |
| Patriots | 40, 0, 142 | 154, 154, 162 | 182, 0, 0 | 0, 0, 182 | 30, 65, 157 | 200, 16, 46 | 0, 34, 68 | 198, 12, 48 |
| Raiders | 40, 40, 40 | 162, 162, 162 | 0, 0, 0 | 162, 162, 162 | 0, 0, 0 | 162, 170, 173 | 0, 0, 0 | 165, 172, 175 |
| Rams | 0, 0, 142 | 255, 202, 0 |  |  | 3, 3, 114 | 255, 184, 28 | 0, 53, 148 | 255, 163, 0 |
| Ravens | 125, 0, 194 | 0, 0, 0 | 81, 0, 101 | 0, 0, 0 | 42, 3, 101 | 16, 24, 32 | 36, 19, 95 | 158, 124, 12 |
| Redskins | 142, 0, 0 | 255, 202, 0 | 134, 0, 0 | 255, 202, 0 | 122, 6, 15 | 255, 184, 28 |  |  |
| Saints | 40, 40, 40 | 162, 121, 0 |  |  | 0, 0, 0 | 179, 163, 105 | 211, 188, 141 | 16, 24, 32 |
| Seahawks | 0, 0, 101 | 0, 101, 40 |  |  | 15, 53, 140 | 0, 132, 61 | 0, 34, 68 | 105, 190, 40 |
| Steelers | 40, 40, 40 | 243, 182, 0 | 0, 0, 0 | 243, 182, 0 | 0, 0, 0 | 255, 184, 28 | 0, 0, 0 | 255, 182, 18 |
| Texans |  |  |  |  |  |  | 2, 16, 24 | 167, 25, 48 |
| Titans |  |  |  |  |  |  | 68, 149, 210 | 12, 35, 64 |
| Vikings | 81, 0, 101 | 215, 170, 0 | 81, 0, 101 | 215, 170, 0 | 67, 44, 103 | 255, 184, 28 | 79, 38, 131 | 255, 198, 47 |

### What the rule gives

The rule gives every color of the sheet's Score bug group as it is committed. That was
checked for all its rows. Nothing has to be named as an exception:

- **A team of the league:** its PNFL 2049 pair with the helmets.
- **A team outside the league:** its FBPro NFL '98 pair with the helmets.
- **Browns:** in neither game file, so their NFL Classic pair with the helmets.
- **Texans, Titans:** in NFL Modern only, so that pair with all three.
- **Oilers:** no colors of today, so their NFL Classic pair with the modern logos.

### What changes on screen

- **Helmets of the 12 teams outside the league:** the game's own 1998 colors, where they
  have their classic ones today: Bears, Bills, Buccaneers, Chiefs, Colts, Cowboys, Jets,
  Oilers, Panthers, Rams, Saints, Seahawks.
- **Helmets of the Giants and the Lions:** their dark jersey, not its trim.
- **Titans:** their modern blue with the helmets and the 1998 logos, not the Oilers' blue.
- **Nothing else:** every other color is the one the scorebug has today, Washington's
  included. That was checked for all 34 team names.

## The tools

A new folder `tools`, next to `src` and `tests`, holds every program that draws a picture
in `docs/images`. They are little tools, not the scorebug's code: they do not ship with
it, they get no tests, and ruff and pyright skip the folder. They run today, and only
their paths change: what each one draws, and how, stays as it is.

| Tool | Draws | Comes from |
| --- | --- | --- |
| `team_colors.py` | `team-colors.png` | `chart24.py` |
| `league_colors.py` | nothing: lists each team's uniform colors in a league file, and the pair the sheet takes from them | `league_teams.py`, and `read_league` and `other_color` in `chart24.py` |
| `score_teams.py` | `score-teams-<network>.jpg` | `teamsall.py` |
| `network_documents.py` | `<season>/<network>.jpg`, `nfl-vs-ours.jpg` | `documents_nd.py` |
| `score_possession.py` | `score-possession.jpg` | `possession2.py` |
| `score_play_clock.py` | `score-play-clock.jpg` | `playclock.py` |
| `score_styles.py` | `score-styles.png` | `styles.py` |
| `plaintext.py` | nothing: the plain text look, for `score_styles.py` | `plaintext.py` |
| `to_jpg.py` | nothing: saves the drawn pictures as the JPGs the documents keep | `to_jpg_compare.py` |
| `nfl_score_styles.py` | `nfl-score-styles.jpg` | `nfl.py` |
| `uniforms_1998.py` | `uniforms-1998.png` | `gud.py` |
| `redraw.py` | every picture above that shows our colors | new |

- **One command:** `uv run python tools/scorebug/redraw.py` starts, one after the other, every tool
  whose picture shows our colors, and they write into `docs/images`. That is all but
  `nfl-score-styles.jpg` and `uniforms-1998.png`, which have only real pictures in them.
- **Same picture, same file:** a JPG is saved the way the committed ones were, at quality
  80, without color subsampling, optimized and progressive. A picture that shows the same
  then comes out as the same file, and git lists only the ones that really changed.
- **The sheet:** all seven groups are drawn from the code, the four sources as they are
  typed in and the Score bug group as the rule gives it. It reads no league file any more,
  so it can be redrawn without the game. It keeps its 33 rows.
- **What the tools read** moves into the project as well, to `tools/scorebug/inputs`, and is kept
  in git so that it cannot be lost, about 52 MB: the 292 real pictures of the networks'
  score bugs, the two pictures of the field, the seven screenshots for
  `nfl-score-styles.jpg`, and `versus-top.png`. No file is larger than 2 MB.
- **What stays outside:** Windows' own fonts `segoeui.ttf` and `segoeuib.ttf` in
  `C:\Windows\Fonts`; and the uniform drawings, which `uniforms_1998.py` keeps loading from
  `https://www.gridiron-uniforms.com`. The two game videos that `score_styles.py` read at
  first are no longer needed: the eight frames it took from them are in
  `tools/scorebug/inputs/score-styles`.
- **Still pasted:** the first CBS pair on `nfl-vs-ours.jpg` is cut out of `versus-top.png`
  and not drawn, as today. It is right as long as CBS's bar and colors stay as they are.

Where the programs and their pictures are today:

| Short | Folder |
| --- | --- |
| R | `<scratchpad 981431028568>\docs-redraw` |
| T | `<scratchpad 981431028568>\team-colors` |
| X1 | `<scratchpad 1dcbd495>` |
| X2 | `<scratchpad 426173016655>` |
| X3 | `<scratchpad 903898277233>` |

- **Programs:** `T\chart24.py`, `T\league_teams.py`, `R\new\teamsall.py`,
  `R\new\documents_nd.py`, `R\new\possession2.py`, `R\new\playclock.py`, `R\new\styles.py`,
  `R\A\plaintext.py`, `R\new\to_jpg_compare.py`, `X1\nfl.py`, `X3\gud.py`.
- **Pictures they read:** `X1\nets\real` (235), `X2\overtime\real` (12),
  `X2\nodown\real` (45), `X1\nbc\field.png`, `R\A\field.png`, `X2\nodown\versus-top.png`,
  and the seven screenshots that `X1\nfl.py` names, in
  `<results 1dcbd495>`.
- **The league files** that `chart24.py` reads until the sources are typed in:
  `E:\SIERRA\FbPro98\PNFL.lge` and `T\cd\NFLPI97.LGE`.
- **These folders can be cleared at any time,** so copying them into the project is the
  first step.

The order of the work keeps one strong check: the tools move first and must draw today's
pictures exactly, before any color changes.

1. Copy the programs and what they read into `tools`.
2. Make each one run from the project, and see that it draws the picture that is committed.
3. Type the four sources into the code, and work out the three by the rule.
4. Draw the sheet from the code. It must come out as the same file as the committed one,
   as none of its colors change.
5. Write `docs/design/scorebug-team-colors.md` and update the other documents.
6. Redraw the pictures.

## What to do when a color changes

`docs/design/scorebug-team-colors.md` is the one place that says it. Everything else only points to it:

- a comment right above the four lists in the code
- step 3 of `docs/design/scorebug-new-season.md`
- a line under "Docs" in `AGENTS.md`

What `docs/design/scorebug-team-colors.md` says:

> # Team colors
>
> Every team color is typed in at one place: four lists in `src/athc/scorebug/teams.py`, one
> for each place the colors come from. Each has a primary and an alternate color for a
> team.
>
> | List | Where it comes from |
> | --- | --- |
> | `PNFL_COLORS` | our league's file |
> | `FBPRO_COLORS` | the NFL league file that came with the game |
> | `NFL_CLASSIC_COLORS` | the 1998 uniforms |
> | `NFL_MODERN_COLORS` | the teams' official colors today |
>
> The scorebug works out its three pairs from them:
>
> - **Helmets:** the league's pair. A team outside the league has the game's.
> - **1998 logos:** the NFL Classic pair.
> - **Modern logos:** the NFL Modern pair.
> - A team that is missing from a list takes the next one that has it.
>
> The sheet `docs/images/scorebug/team-colors.png` is drawn from the same lists.
>
> ## When a color changes
>
> 1. Change it in the list it comes from.
> 2. Redraw the pictures: `uv run python tools/scorebug/redraw.py`
> 3. Run the tests: `uv run pytest --no-cov tests/unit/scorebug/test_teams.py tests/unit/scorebug/test_bars.py`
> 4. Look at the sheet and at one `score-teams` picture.
>
> ## A new league file
>
> `uv run python tools/scorebug/league_colors.py "<file.lge>"` lists each team's uniform colors,
> and the pair to type into `PNFL_COLORS`:
>
> - **Primary:** the dark jersey.
> - **Alternate:** the dark jersey's stripe. Where that is white or the jersey's own color,
>   the next part down the uniform that is neither: pants, pants stripe, sock, then helmet.
>
> CBS has its own list, `CBS_COLORS`, in the same file.

## Tests

- `tests/unit/scorebug/test_teams.py` and `tests/unit/scorebug/test_bars.py` follow the new names. The colors they
  expect change only where "What changes on screen" says so.
- New tests check the rule, not the lists: one team for each step of each of the three
  chains, the Titans, the Oilers, and that every team name in `CITIES` gets three pairs.
- A color change then touches a list, and a test only if it names that color.
- The tools get no tests. Each is run once after it moved, to see that its picture comes
  out as the committed one.

## Documents

- `docs/design/scorebug.md`: the paragraph on team colors. Its line that the networks' own
  pictures never go into this repository is made to fit: the ones the tools read are in
  `tools/scorebug/inputs`.
- `docs/design/scorebug-new-season.md`: step 3 points to `docs/design/scorebug-team-colors.md`, step 5 names the command
  for each picture, and the line for `team-colors.png` says what the sheet shows now.
- `docs/design/scorebug-team-colors.md`: new.
- `AGENTS.md`: one line under "Docs", that a color change follows `docs/design/scorebug-team-colors.md`,
  and one that `tools` holds little helper programs, without tests, lint or type check.
- `README.md`, `TODO.md`: where they name what changed.
- `pyproject.toml`: ruff skips `tools`. Pyright already looks at `src` and `tests` only.

## Where it is built

On the branch `worktree-docs-pictures`, which already has the sheet and the redrawn
pictures. Pictures cannot be merged, so two branches that both redraw them would collide.

## Left to the builder

- How `Team` and `find_team` are written, as long as the rule above is what they follow.
- How `tools/scorebug/inputs` is laid out inside.

## Proposed, not yet confirmed

These are proposals of this document, not decisions that were made in the talk before it:

- **Names:** `Pair`; the four lists `FBPRO_COLORS`, `PNFL_COLORS`, `NFL_CLASSIC_COLORS` and
  `NFL_MODERN_COLORS`; `pnfl`, `classic` and `modern` on a `Team`; the three new names for
  CBS's list; the names of the tools.
- **A tool that lists a league file's colors.**
- **Two lines in `AGENTS.md`.**
- **Built on the documents' branch.**
