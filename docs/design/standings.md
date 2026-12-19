# standings

Show a league's standings as played so far, from its current `.lge` and `.dat` files: an ESPN-style page, opened in the browser; with `-`, the division standings with each team's playoff chance in the console instead.

Usage, the order, the page, output and exit codes: [usage/standings.txt](../usage/standings.txt).

## How it works

- The command finds the league's folder from `path` in its `league.toml` and
  reads `<league>.lge` with `fbpro98_lge`, then `<league>.dat` with
  `fbpro98_stats`. These steps, the `OUTPUT` check, the `FAIL` line for a
  `.dat` that does not fit and the writing and opening of the page are in
  `cli/_page.py`, which `athc fpi` ([fpi.md](fpi.md)) calls too.
- `fbpro98_standings` counts one touchdown record per team from the `.dat`
  and orders the teams: the game's division standings, any teams by record,
  each seed's tie-break and the rankings' places decided so far. The
  command passes one
  fixed coin-toss seed, so the same files always show the same order.
- A `.dat` that does not fit the `.lge` (a record for a team the file does
  not have) is a `StandingsError` from the library; the command raises it
  again as a `FileFormatError` naming the `.dat`, so the user sees a `FAIL`
  line, never a traceback.
- `records.py` builds each team's row from the regular-season games only:
  overall, home, away, division and conference records, points for and
  against, the streak; the records on grass, turf, indoors, outdoors (the
  home team's stadium type) and in overtime games; SOS and SOV, the
  opponents' combined W-L-T %, an opponent once per game against it, SOV
  over the games won; the record against each division, in file order.
  Playoff games never count.
- Every W-L-T % (PCT, SOS, SOV, the race's best and worst records) is
  `fbpro98_standings.wlt_percentage`, so what a tie is worth is said once,
  in the library.
- `views.py` lays out the console's text: each column as wide as its
  widest entry across every division, names left-aligned, numbers
  right-aligned. It is each division in file order, a blank line between,
  with ESPN's Division-tab columns and `PLAYOFF %` (none without a
  bracket); a team that has clinched its division on top, and a team's mark
  leading its name with a dash, as NFL.com writes it (`z-San Diego
  Chargers`).
- `OUTPUT` is the page: `standings.html` in the current folder when none is
  given, that name inside a folder, `.html` added to a name with no
  extension; any extension but `.html` or `.htm` (any case) is a usage
  error, and `-` prints the console's text instead. The command writes
  `html.py`'s page, replacing an existing one and creating missing
  folders, as every `OUTPUT` does, opens it in the default
  browser, and prints only `OK <path>: written`.

### The playoff chance

- Each game left has its home team's chance from FiveThirtyEight's NFL Elo
  (`elo.py`, after `forecast.py` of github.com/fivethirtyeight/nfl-elo-game):
  every team starts the season at 1505, no home edge; each played
  regular-season game, in week order then file order, moves the two ratings
  by K = 20 times the margin multiplier times (result − chance). The games
  left use the ratings after the last played game; they do not move inside
  an imagined season.
- Per conference, only the games that can matter count: when each of its
  teams has a game left, the games with one of its teams (no level group can
  then reach strength of schedule); otherwise every game left.
- At most 12 such games (4,096 results): every result is tried with
  `PlayoffRace.chances`. The chance sums each result's Elo chance (its
  games' chances multiplied, exact fractions) times the berth share. A mark
  or a 100%/0% holds in every result.
- More: 10,000 seasons drawn with the command's seed, each game won by its
  home team with its chance. The chance is their mean; the marks come only
  from bounds on each team's best and worst record, which every result
  agrees with; no bye mark, no scenarios.
- After the regular season: the final standings, and the file's playoff
  games once they name every playoff team.
- Marks, ESPN's: `*` division and bye, `z` division, `y` wild card (no chance
  at the division), `x` berth, `e` eliminated; the first that applies.
  `PLAYOFF %`: `100%`/`0%` only when proven, else rounded half up, `>99%` and
  `<1%` at the ends.

### The page

- ESPN's standings frame only, from the heading to the glossary: Standings,
  Playoff, Expanded and Vs. Division tabs, each with its heading (`PNFL
  Standings 2049`: the league's name and the file's season year). One file,
  inline CSS: hidden radio buttons switch the tabs and groups. One small
  inline script, the frame's, sorts the tables; the page makes no outside
  request.
- Sorting, ESPN's: W, L, T and PCT sort on Standings, Expanded and
  Vs. Division, and PF, PA, DIFF and STRK on Standings too; nothing sorts on
  Playoff. PLAYOFF %, which ESPN's standings do not have, sorts as well: a
  team that is in as 1, one that is out as 0, any other by its chance. A click on a heading sorts by it, the best first (the fewest L
  and PA, the most of the rest), and a second click reverses it; Enter and
  Space do the same. Every section of the table sorts together, each within
  itself, as ESPN's divisions do. Each cell of a sortable column carries the
  value it sorts by (`data-sort`): its number, PCT to six decimals, STRK the
  run's length, a losing run below zero. The tables open marked as sorted by
  PCT, as ESPN's are. Level teams keep the order the page opened in.
- The frame is `frame.py`, shared with the power index page
  ([fpi.md](fpi.md)): the style rules (each tab's selectors and table width
  from the tabs a page names, the group buttons' rules only for a page with
  groups, a page's own table rules after the widths and its other rules
  before the glossary's), the tab bar, the table, the glossary, and the
  sorting: its rules, its script and the attributes that make a heading
  sort. The Playoff Picture's rules and the Rankings table's are this
  page's own.
- Playoff Picture, a tab of its own after ESPN's four, as ESPN and NFL.com
  keep clinching scenarios apart from the standings: only with two weeks
  left (the third-from-last week has no game left). Per conference, the
  teams clinched and eliminated on one line each, then the scenarios, each
  team's conditions indented under it; no glossary.
- Rankings, the last tab, not ESPN's: only once the regular season is
  over. Its places are `fbpro98_standings`'s `known_rankings()` (the rule
  in [fbpro98_standings.md](fbpro98_standings.md#known-places)). One table
  under the league's name, every place numbered from 1: a decided place
  with its team's name, an open place its number only; no glossary.
- Every tab but Playoff, Playoff Picture and Rankings: League, Conference
  and Division buttons, Division shown first. Division: each division's
  table in standings order, a team that has clinched it on top. Conference
  and League: the teams by record, no division winners first.
- Vs. Division: W-L-T-PCT, then the record against each division in file
  order (the AFC's first), a line before each conference's; `AFC E` for AFC
  East, the whole division name where two of a conference share an
  initial; `--` with no game, as on Expanded's OVERTIME.
- Playoff: each conference's teams in conference standings order, numbered
  (the seeds), with SOS, SOV and REASON: the first tie-breaker that placed
  the team above teams level with it on W-L-T % while seeding, as ESPN's
  does; a division winner no seeding tie placed shows its division's.
  Teams are named as the scenarios name them; `--` when none did.
- Marks as a superscript before the name on every tab; each table tab ends
  with a glossary of its columns and the marks the bracket can give, right
  under its tables. A glossary entry never splits across the glossary's
  columns; a long one wraps inside its own. Hovering over a column's
  heading shows its glossary line, as on ESPN. The glossary lines are
  ESPN's own words (`Conference Tie Break Used`, `vs. AFC East`).
  PLAYOFF %'s is the line ESPN's power index gives its PLAYOFF% column,
  with the league's name where ESPN writes NFL; the power index page says
  the same line. The columns ESPN's page does not explain (GRASS to
  OVERTIME) keep ours.
- Each group is one table, so every section's columns line up. A table is
  as wide as its columns, Rankings' too, its team column alone.
  In a narrower window a table shrinks with the window, down to what its
  columns need. The team column is 165 pixels on every tab, seed and mark
  included: a name too long for it ends in an ellipsis, and hovering over
  any team shows its whole name. Each tab's
  number columns are one width, 50 pixels, as ESPN's share one: sized by
  their own text, like columns came out uneven (T narrower than W and L).
  W, L and T, two digits at most, are 34 pixels. A column whose heading
  needs more keeps what it needs (PLAYOFF %, INDOORS to OVERTIME). On
  Playoff, REASON takes what is left of the page's 880 pixels and wraps
  where it must.
  Playoff has lines before W, DIV and REASON; Expanded before W, GRASS and
  OVERTIME. REASON is free text and wraps within its table. Text colors,
  sizes and the glossary's spacing follow ESPN's.
- Scenarios (exact mode, two weeks left): per goal not settled (division,
  berth, bye), the results that make it sure, then those that leave it to a
  points tie-breaker or the coin. Each is reduced to a minimal product of
  sums and a minimal sum of products (Quine-McCluskey); the one naming fewer
  results is written ("if all of this happens" on a tie), the other when it
  has more than 8 lines, else "too many to list" with the share of the ways
  the games left can go, each way counted once. Each search stops as soon
  as its form cannot fit in 8 lines.

### Layout

```
src/athc/standings/        # tool logic (no Click)
├── __init__.py            # public API
├── records.py             # Split, Row, rows_of(): each team's row values
├── views.py               # standings_lines(): the console's text
├── elo.py                 # ratings(), home_chance(): FiveThirtyEight's Elo, up to a week on request
├── race.py                # picture_of(): marks and chances, exact or estimated
├── scenarios.py           # scenarios_of(): what each team needs, as sentences
├── frame.py               # the page frame: style rules, tab bar, table, glossary
└── html.py                # page(): the ESPN-style standings page

src/athc/cli/standings.py  # Click leaf command
src/athc/cli/_page.py      # the steps the standings and fpi commands share
```

### Boundaries

- Reads the `.lge` and the `.dat` only; writes only the page, and asks the
  system to open it.
- The playoff chance needs a bracket that splits evenly between the
  conferences; otherwise the console has no `PLAYOFF %` and the page's
  Playoff tab says why.
- The game writes one or two conferences; an unnamed one shows as AFC (first)
  or NFC (second).
- The tool package never prints and never touches Click; the command does
  both.

### Exit codes

| Exit | Meaning |
|---|---|
| `0` | **Done** — the page written and opened, or the standings printed. |
| `2` | **Error** — a `FAIL` line: no league, no `path` in `league.toml`, a missing or broken `.lge` or `.dat`, a `.dat` that does not fit the `.lge`; a page that cannot be written; or a bad option or an `OUTPUT` that is not an HTML page (Click). |

The shared scheme: [architecture.md](architecture.md#console-run-log-and-errors).

### Tests

- `tests/unit/standings/` — row values (surfaces, overtime, SOS, SOV) and
  the console table on small leagues built in code, and the
  rows checked against real `.lge` files; the Elo ratings and chances
  worked by hand; the race (exact at 12 games, estimate at 13, Elo-weighted,
  bounds against the exact answer), the scenarios' forms, words and
  two-weeks gate, the page frame's style rules, tab bar and table, and the
  page's tabs, groups, columns, REASON, marks and glossaries; the Rankings
  tab with a game left, and with the season over before and after places
  are decided.
- `tests/integration/test_standings.py` — the command end to end on a real
  PNFL `.lge` and `.dat` pair from a regular season's end, printed with
  `-`, against a golden in `expected/`; a pair from before week 1; a
  missing, broken or ill-fitting `.dat` each gives its `FAIL` line; the
  page's name (default, folder, a folder with a dot, no extension, `.html`
  and `.htm` in any case, other extensions refused, an existing page
  replaced, missing folders created); pages for
  2049 after weeks 13, 14 and 15, 2048's season end and before week 1
  against goldens, the page opened once (never a real browser), and the
  week-15 marks checked against every way week 16 can go; the Rankings tab
  on 2048 after week 16 and 2047 after each playoff round and the final,
  each against a golden written by hand, and no Rankings tab before week 1
  or with 18 or 9 games left.
