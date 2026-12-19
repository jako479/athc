# fpi

Show a league's power index and playoff projections, from its current `.lge` and `.dat` files: an ESPN-style Football Power Index page, opened in the browser. It follows the FPI and Projections tabs of espn.com/nfl/fpi.

Usage, the columns, output and exit codes: [usage/fpi.txt](../usage/fpi.txt).

## How it works

- The command is built as `athc standings` is ([standings.md](standings.md)), and the two share their steps in `cli/_page.py`: the `OUTPUT` check, reading `<league>.lge` and `<league>.dat` from `path` in `league.toml`, the `FAIL` line for a `.dat` that does not fit the `.lge`, and writing and opening the page.
- `power.py` builds the FPI tab's rows and `projections.py` the Projections tab's; `html.py` lays out the page on the standings page's frame (`standings/frame.py`).
- One fixed seed (0) for the coin toss and the seasons drawn, so the same files always give the same page.
- `OUTPUT` is the page: `fpi.html` in the current folder when none is given, that name inside a folder, `.html` added to a name with no extension; any extension but `.html` or `.htm` is a usage error. The page is the command's only output, so `-` is refused with the same error. The command prints only `OK <path>: written`.

### The ratings

- The ratings are the standings page's: FiveThirtyEight's NFL Elo (`standings/elo.py`), every team starting the season at 1505, no home edge, nothing carried over from the season before. Only regular-season games move them.
- FPI is (rating - 1505) / 25: points above or below an average team. 25 Elo points to a point of margin is FiveThirtyEight's rule of thumb.

### The FPI tab

Each team's row, in rank order (`power_rows`):

| Column | Rule |
| :--- | :--- |
| W-L-T | The regular-season record, always three numbers. |
| FPI | (rating - 1505) / 25, one decimal. |
| RK | The rank by FPI, 1 the best. Level teams keep file order; every team has its own rank. |
| TREND | The rank the week before less the rank now. The week before is the ratings after every played week but the latest one with a game (`elo.ratings(lge, weeks)`); no trend until two weeks have games. |
| OFF, DEF | `o` is the team's points scored per game less the league's average per team per game; `d` is that average less its points allowed per game. OFF = (FPI + o - d) / 2 and DEF = (FPI - o + d) / 2: they add up to FPI. A team without a game has `o` and `d` 0. |
| SOS | The rank of the schedule played, 1 the hardest: the opponents' average FPI now, an opponent once per game. |
| REM SOS | The same for the regular-season games left. |

- SOS and REM SOS rank only the teams that have a schedule to rank: a team without a played game has no SOS, one without a game left no REM SOS, and shows `--`. Level schedules keep file order.
- A value that rounds to zero prints `0.0`, never `-0.0`.

### The Projections tab

Each team's row (`projections_of`), shown by projected wins, most first, level teams in rank order:

- PROJ W-L: the wins so far plus the team's Elo chance in each regular-season game left, and the same for the losses. Exact, not drawn; ties are in neither number.
- PLAYOFF%, WIN DIV%, a column per later playoff round and WIN SB%: the share of the seasons drawn in which the team makes the playoffs, wins its division, is still in when that round is played, and wins the last round. A team sitting a round out with a bye is still in.
- The round columns follow the league file's playoff rounds (`round_names`). The first round has no column: PLAYOFF% is it. The last round is SB; with two conferences the one before is CONF and the one before that DIV; any other is `MAKE RD <n>%`, numbered from the first. The PNFL (four teams a conference, three rounds) shows PLAYOFF%, WIN DIV%, MAKE CONF%, MAKE SB% and WIN SB%.
- A share is a percent with one decimal, a half rounded up, exactly. `100.0` and `0.0` are rounded shares, not proof; the standings page's marks are the proof.

### The seasons drawn

- 10,000 seasons (`SIMULATIONS`). The ratings stand as they are after the played games; they do not move inside a drawn season.
- Each regular-season game left is won by its home team with its Elo chance.
- Each drawn season is seeded by the standings library: `PlayoffRace.seeding` gives each conference's teams in one of the orders the season allows, division winners first, a tier of teams it cannot separate in a drawn order, each order as likely as `PlayoffRace.chances` counts it ([fbpro98_standings.md](fbpro98_standings.md)).
- The field is each conference's first places. After the regular season nothing in it is drawn, so the seeding is worked out once; and once the file's playoff games name every playoff team, they are the field, as on the standings page, however they split between the conferences: the game picks its own field, and the PCFL's has had three teams of one conference and five of the other.
- The bracket, round by round:
  - A round the file has in full (every game played or naming both teams) is taken from the file: a played game's winner advances, any other game is drawn. It is taken only when the teams still in can play it: each team in it is still in and plays once. Its games may cross the conferences, as the PCFL's do.
  - Any other round is paired from the seeds: in each conference the worst seeds left play, best against worst, and the rest sit out. The last round of a two-conference league is the two teams left, its two conference champions. When a conference has too few teams left for its games (a named field that does not split between the conferences), the league's worst seeds left play instead, best against worst.
  - A playoff game is won by Elo chance, no home edge.
- One set of drawn seasons feeds every column, as ESPN's does, so the columns always agree: PLAYOFF% is never below a later round. PLAYOFF% can differ by under a point from the standings page, which tries every result when few games are left.

### No bracket

Without a bracket the Projections tab shows only W-L-T and PROJ W-L, and the reason heads it, as on the standings page's Playoff tab:

- The standings library's reasons (`bracket_of`): no playoff games, a field or byes that do not split evenly between the conferences, more divisions than places.
- `The playoff rounds do not form a bracket.`: a round's games do not split evenly between the conferences or need more teams than are left, the rounds do not leave one champion, a conference has fewer teams than places, or the league has more than two conferences.

### The page

- The standings page's frame: the same fonts, colors, tabs, table, shading and glossary, in one file with inline CSS. The tabs switch with CSS alone.
- Two tabs, FPI first, each with the heading `<league> Football Power Index <season>`, which is the title too. Each tab is one table of every team, the team column headed `TEAM`; no League, Conference and Division buttons, no marks. Each table is as wide as its columns, as on the standings page: the team column is 165 pixels on both tabs, a name too long for it cut off with an ellipsis and shown whole on hover; W-L-T is 81 pixels on both tabs (as much room before its widest record as the FPI column leaves before its numbers); the FPI tab's seven other number columns are one width, 64 pixels (what the longest heading, REM SOS, needs, with 9 pixels a side), so none stands apart; Projections' other number columns are one width too, 94 pixels (what MAKE CONF% needs). In a narrower window a table shrinks.
- The FPI tab's header has a row above its columns naming two groups, as ESPN's does: POWER INDEX (FPI to DEF) and RANKS (SOS, REM SOS), a line before each.
- TREND: an arrow up in green (`#094`), down in red (`#d00`), `--` in gray (`#6c6d6f`) for no change or no week before.
- Under each table a note on where the numbers come from, then the glossary of the tab's columns. A glossary line is ESPN's own, word for word and in its capitals, wherever it holds here, with the league's name where ESPN writes NFL; W-L-T's and part of PROJ W-L's do not hold and are ours. SOS's and REM SOS's end with ours, "1 is the hardest.", as ESPN's lines do not say which end rank 1 is (on ESPN's own page it is the hardest too). Hovering over a column's heading shows its glossary line, as on ESPN.
- Sorting: every column sorts, TEAM included. A click on a header sorts by it, the best first (the highest FPI, OFF, DEF, PROJ W-L, W-L-T % and chance; rank 1; the biggest rise; A to Z), and a second click reverses it; Enter or Space on a header does the same. A `--` cell is always last, except a TREND of no change, which sorts as 0; level teams keep the order the page opened in. The sorted header shows an arrow and carries `aria-sort`; the page opens sorted by FPI and by PROJ W-L. The shading of every second row follows the new order.
- One small inline script, the frame's, does the sorting; the page makes no outside request. Each cell carries the value it sorts by (`data-sort`: a rank or a trend as a whole number, any other value to six decimals, far past where two machines' floats differ) and each header which end comes first (`data-first`), so the script never reads the printed text. Without script the page shows its opening order, and its headers are not underlined: the script marks each table it sorts, and the underline and pointer apply only to a marked table. The standings page sorts with the same script.

### Layout

```
src/athc/fpi/              # tool logic (no Click)
├── __init__.py            # public API
├── power.py               # power_rows(): the FPI tab's rows
├── projections.py         # projections_of(): the Projections tab's rows, the seasons drawn
└── html.py                # page(): the Football Power Index page

src/athc/cli/fpi.py        # Click leaf command
src/athc/cli/_page.py      # the steps the standings and fpi commands share
```

It uses the standings tool's Elo (`elo.py`), rows (`records.py`) and page frame (`frame.py`), and the standings library's bracket, drawn seeding and playoff rounds.

### Boundaries

- Reads the `.lge` and the `.dat` only; writes only the page, and asks the system to open it.
- ESPN's Efficiencies tab and its ST and AVGWP columns are left out: they need play-by-play data. No season drop-down, "last updated" line or team logos.
- The pairing of a round the file does not name yet, best seed against worst, is only checked against the PNFL's bracket; no other league's is known.
- Until the file names the field, it is each conference's first places, as on the standings page. The PCFL's real fields do not split evenly between its conferences, so its chances before then are for a field the game may not pick; once the file names the field and plays its games, the page follows the file.
- The game writes one or two conferences; a league with more has no bracket here.
- The sorting script is not run by the tests, which have no browser: they check what it reads, and it was clicked through by hand.
- The tool package never prints and never touches Click; the command does both.

### Exit codes

| Exit | Meaning |
|---|---|
| `0` | **Done** — the page written and opened. |
| `2` | **Error** — a `FAIL` line: no league, no `path` in `league.toml`, a missing or broken `.lge` or `.dat`, a `.dat` that does not fit the `.lge`; a page that cannot be written; or a bad option or an `OUTPUT` that is not an HTML page, `-` included (Click). |

The shared scheme: [architecture.md](architecture.md#console-run-log-and-errors).

### Tests

- `tests/unit/fpi/` — on small leagues built in code: the FPI tab's values worked by hand (FPI, OFF and DEF, ranks, TREND, SOS, REM SOS, before week 1); the projected record, the shares' sums, each game drawn with its chance, the field after the regular season, played and named playoff games, byes, a round partly named, every no-bracket case, and the played playoff games of real PNFL and PCFL files; and the page's tabs, columns, formats, orders, sort values, note and glossaries.
- `tests/integration/test_fpi.py` — the command end to end on real PNFL `.lge` and `.dat` pairs: pages for 2048's season end, before week 1 and 2049 after week 15 against goldens in `expected/`, with the full 10,000 seasons; the records against the file's scores; the page's name (default, folder, a folder with a dot, no extension, `.html` and `.htm` in any case, other extensions and `-` refused, an existing page replaced, missing folders created); the page opened once (never a real browser); and a missing, broken or ill-fitting `.dat` each giving its `FAIL` line.
