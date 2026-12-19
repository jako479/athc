# athc fpi: design

A new command, `athc fpi`, writes an ESPN-style Football Power Index page for the league: the FPI and Projections tabs of espn.com/nfl/fpi, filled from the league's own files with FiveThirtyEight's Elo ratings.

## Why

The standings page already rates every team to get `PLAYOFF %`. The same ratings can show who is strongest and how the season is likely to end, as ESPN's FPI pages do.

## Goals

- `athc fpi [OPTIONS] [OUTPUT]`, built exactly as `athc standings` is: same options, help layout, `OUTPUT` rules, messages, errors and exit codes.
- One HTML page, opened in the browser. No console output but the `OK` line.
- The page looks like the standings page: same frame, fonts, colors, tabs, tables, shading and glossary.
- Two tabs: FPI and Projections.
- Every column sorts on a click.
- Reads the league's current `.lge` and `.dat` only.

## Not in this change

- ESPN's Efficiencies tab, and its ST and AVGWP columns: they need play-by-play data.
- A season drop-down, a "last updated" line, team logos.
- Console output: `-` is not offered.
- A home edge, or ratings carried over from the season before: the ratings are the standings page's.

## Must not happen

- The standings page changes in any way: its goldens stay as they are.
- The styling or table code exists twice.
- The two commands each carry their own copy of the same steps: finding the league's folder, reading its `.lge` and `.dat`, checking `OUTPUT`, writing the page and opening it.

## The command

- `athc fpi [OPTIONS] [OUTPUT]`, with `--league NAME` and `-h, --help`.
- `OUTPUT`: an `.html` or `.htm` file, or a folder; default `fpi.html` in the current folder. `-` is refused with the extension error, as `convert-pdb` refuses it.
- It reads `<league>.lge` and `<league>.dat` from `path` in `league.toml`, writes the page (replacing one, creating folders), opens it and prints `OK <path>: written`.
- Every error is the standings command's: no league, no `path`, a missing or broken file, a `.dat` that does not fit the `.lge`, a bad `OUTPUT`. Exit 0 or 2.

## The page

- Heading on both tabs, and the title: `<league> Football Power Index <season>`.
- Each tab is one table of every team, the team column headed `TEAM`. No League, Conference and Division buttons, no marks.
- Each table is as wide as its columns: the team column is 165 pixels on both tabs, a long name cut off and shown whole on hover; W-L-T is 81 pixels on both tabs, the FPI tab's other number columns are one width, 64 pixels, and Projections' other number columns 94 pixels.
- Under each table, a note, then the tab's glossary.
- Note: `FPI is each team's strength in points against an average team, from FiveThirtyEight's Elo ratings of the games played. Projections come from 10,000 seasons played out with those ratings, the results so far and the games left.`

### FPI tab

Teams in RK order. A header row above the columns names two groups, as ESPN's does: POWER INDEX and RANKS, with a line before each.

| Column | Group | Value |
| :--- | :--- | :--- |
| W-L-T | | The regular-season record, always three numbers: `13-1-0`. |
| FPI | POWER INDEX | (Elo rating - 1505) / 25: points above or below an average team. One decimal. |
| RK | POWER INDEX | Rank by FPI, 1 the best. Level teams keep file order; every team has its own rank. |
| TREND | POWER INDEX | Rank the week before less the rank now: `&uarr;3` in green (`#094`), `&darr;1` in red (`#d00`), `--` in gray (`#6c6d6f`) for no change. |
| OFF | POWER INDEX | The offense's part of FPI. One decimal. |
| DEF | POWER INDEX | The defense's part of FPI. One decimal. |
| SOS | RANKS | Rank of the schedule played, 1 the hardest: the opponents' average FPI now, an opponent once per game. `--` before any game. |
| REM SOS | RANKS | The same for the regular-season games left. `--` when none is left. |

- The week before: the ratings after every played week but the latest one with a game. `--` for every team until two weeks have games.
- OFF and DEF: `o` is the team's points scored per game less the league's average per team per game; `d` is that average less its points allowed per game. OFF = (FPI + o - d) / 2 and DEF = (FPI - o + d) / 2, so they add up to FPI, and equal `o` and `d` when FPI equals the team's average margin. Regular-season games only; 0 with no game.
- A value that rounds to zero prints `0.0`, never `-0.0`.

### Projections tab

Teams by projected wins, most first; level teams in RK order.

| Column | Value |
| :--- | :--- |
| W-L-T | As on the FPI tab. |
| PROJ W-L | Wins so far plus the chance of each game left, and the same for losses: `12.6-4.4`. Exact, not drawn. Ties are in neither, as on ESPN. |
| PLAYOFF% | Share of the seasons drawn in which the team makes the playoffs. |
| WIN DIV% | Share in which it wins its division. |
| MAKE DIV% | Share in which it plays in the round two before the last. |
| MAKE CONF% | Share in which it plays in the round before the last. |
| MAKE SB% | Share in which it plays in the last round. |
| WIN SB% | Share in which it wins the last round. |

- Every share is a percent with one decimal: `100.0`, `37.2`, `0.0`.
- The round columns follow the league file's playoff rounds. The first round has no column: `PLAYOFF%` is it. With two conferences the last round is SB, the one before CONF, the one before that DIV; any other round is `MAKE RD <n>%`, numbered from the first. With one conference only the last round has a name.
- The PNFL (four teams a conference, three rounds) shows PLAYOFF%, WIN DIV%, MAKE CONF%, MAKE SB% and WIN SB%.
- The final is called the Super Bowl, as the manual calls it.
- Without a bracket (the standings library's `NoBracket`, or rounds that do not form a bracket): only W-L-T and PROJ W-L, and the reason heads the tab, as on the standings page's Playoff tab.

### Sorting

- Every column of both tabs sorts, TEAM included: a click on its header sorts by it, a second click reverses it. Enter or Space on a header does the same.
- First click: the best first. FPI, OFF, DEF, PROJ W-L (by wins) and every percent: highest first. RK, SOS and REM SOS: 1 first. W-L-T: best W-L-T % first. TREND: biggest rise first. TEAM: A to Z.
- A `--` cell is always last. Level teams keep the order the page opened in.
- Sortable headers are underlined, as ESPN's are, with a pointer cursor. The sorted one shows an arrow after its name and carries `aria-sort`. The page opens sorted as said above: FPI on the FPI tab, PROJ W-L on Projections.
- The shading of every second row follows the new order.
- One small inline script does it; the page stays one file with no outside request. Each cell carries its exact sort value (`data-sort`), so the script never reads the printed text. Without script the page shows its opening order.
- The tabs still switch with CSS alone. The standings page gets no script.

### The seasons drawn

- 10,000 seasons, one fixed seed (0), so the same files always give the same page.
- Ratings: `athc.standings.elo`, as they stand after the played games; they do not move inside a drawn season.
- Each regular-season game left is won by its home team with its Elo chance.
- Each drawn season is ranked by the standings library. A tier of teams it cannot separate is put in a drawn order, each order as likely as another, as `PlayoffRace.chances` counts them.
- The field: each conference's first places, division winners first. After the regular season, the file's named field once it names every team, as on the standings page.
- The bracket, round by round in file order:
  - A round the file has in full (every game played or naming both teams) is taken from the file: a played game's winner advances, any other is drawn.
  - Any other round is paired from the seeds: in each conference the worst-seeded teams left play, best against worst, and the rest sit out (a bye). The last round of a two-conference league is its two conference champions.
  - A playoff game is won by Elo chance, no home edge.
- The rounds form a bracket when each round's games split evenly between the conferences, never need more teams than are left, and leave one champion. Otherwise there is no bracket (reason: `The playoff rounds do not form a bracket.`).
- After the regular season nothing in the regular season is drawn, so the seeding is worked out once.

## Approaches

1. **One set of drawn seasons for every Projections column (chosen).** As ESPN does it. The columns always agree with each other (PLAYOFF% is never below a later round). PLAYOFF% can differ by under a point from the standings page, which tries every result when few games are left.
2. Take PLAYOFF% and WIN DIV% from the standings page's exact race and draw only the playoff rounds. The two pages would match, but a drawn round could show above an exact PLAYOFF%.
3. Work the rounds out exactly. Not possible in general: the two conferences share games left, and tied tiers multiply the orders.

## Code

```
src/athc/fpi/              # tool logic (no Click)
├── __init__.py            # public API
├── power.py               # the FPI tab's rows
├── projections.py         # the Projections tab's rows: the seasons drawn
└── html.py                # page(): the FPI page

src/athc/cli/fpi.py        # Click leaf command
```

- `athc.fpi` uses the standings tool's Elo (`elo.py`), rows (`records.py`) and page frame.
- `src/athc/standings/frame.py` (new): the style rules and table code both pages share; `standings/html.py` and `fpi/html.py` build on it.
- `athc.standings.elo.ratings` takes an optional number of weeks, for TREND.
- `fbpro98_standings`: `PlayoffRace` gains one drawn seeding of an imagined season (each conference's teams in order and its division winners), and the library exports the playoff rounds of a file.
- `src/athc/cli/_page.py` (new): the steps both commands share, written once: the `OUTPUT` check, reading the league's two files, the `FAIL` line for a `.dat` that does not fit, and writing and opening the page. `cli/standings.py` and `cli/fpi.py` both call it; the standings command behaves exactly as before.
- Entry point `fpi = "athc.cli.fpi:fpi"` in `pyproject.toml`.

## Docs and tests

- New: `docs/design/fpi.md`, `docs/usage/fpi.txt`, `tests/unit/fpi/` with its `README.md`, `tests/integration/test_fpi.py` with goldens.
- Updated: wherever `standings` is listed as a command, a usage file or an `OUTPUT` command (architecture, the READMEs, the usage README, the help and root tests, the test matrices, packaging); `standings.md` and `fbpro98_standings.md` for the moved and new code; STATUS, WORKLOG and CHANGELOG.
- Tests mirror the standings command's: values worked by hand on small leagues built in code, the page's structure, the command end to end on the real PNFL pairs against goldens, every `OUTPUT` and error case, the help screen.

## Calls made without asking

- The name `athc fpi` and the default `fpi.html`.
- The OFF and DEF split.
- SOS and REM SOS by the opponents' average FPI.
- One set of drawn seasons for every Projections column, so PLAYOFF% can differ a little from the standings page.
- Best-against-worst pairing for a round the file does not name yet. Only the PNFL's bracket is known; it matches.
- No marks; rank ties in file order.
- Every column sorts, TEAM and TREND included; which end comes first on the first click.
