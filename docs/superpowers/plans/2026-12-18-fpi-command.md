# athc fpi Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A new `athc fpi` command that writes an ESPN-style Football Power Index page (FPI and Projections tabs) from the league's `.lge` and `.dat`.

**Architecture:** A new tool package `src/athc/fpi/` beside `src/athc/standings/`, with its Click leaf in `src/athc/cli/fpi.py`. It reuses the standings tool's Elo ratings and rows, and a page frame split out of `standings/html.py`. The standings library gains one drawn seeding of an imagined season, which the projections play a bracket from.

**Tech Stack:** Python 3.13, Click, pytest; no new dependency.

**Spec:** `docs/superpowers/specs/2026-12-18-fpi-command-design.md`. Read it first; this plan does not repeat its tables.

## Global Constraints

- Model everything on `athc standings`: read `src/athc/cli/standings.py`, `src/athc/standings/`, `docs/design/standings.md`, `docs/usage/standings.txt`, `tests/unit/standings/` and `tests/integration/test_standings.py` before writing anything, and copy their patterns.
- The standings page must not change by one byte: `tests/integration/expected/standings_*.html` and `standings_console.txt` are never edited.
- No styling or table code exists twice.
- Every text file is UTF-8 with CRLF line endings and a final newline. The Write tool writes LF: convert and check each new file.
- Commits: one line, prefixed with the tool (`fpi:`, `standings:`, `fbpro98_standings:`, `docs:`). Never name an AI tool anywhere.
- Never write "special teams".
- `uv run pytest`, `uv run ruff check .`, `uv run ruff format .` and `uv run pyright` all green at the end; coverage stays at or above 92%. Never run any of them before changing something. One command per call, never chained.
- Every limit gets a test at the limit and one past it.
- The seasons drawn are `athc.fpi.projections.SIMULATIONS = 10_000` with seed 0. Tests that do not read a share patch it to 100, as `few_seasons` does in `tests/integration/test_standings.py`.
- Watch the suite's time: say in the report how many seconds the new tests add.

## Review Focus

1. Before week 1 (no game played): every FPI is `0.0`, TREND, SOS are `--`, PROJ W-L comes from even chances; nothing divides by zero. Test in Tasks 4, 5 and 7.
2. After the last playoff game: the champion shows `100.0` in every column, every other team `0.0` in WIN SB%; nothing is drawn wrongly. Test in Tasks 5 and 7.
3. A league file with no playoff games, or rounds that do not form a bracket: the Projections tab shows W-L-T and PROJ W-L with the reason; no traceback. Test in Tasks 5 and 6.
4. A playoff round only partly named (a game with a team still `None`): it is paired from the seeds, not read from the file; no crash. Test in Task 5.
5. A team name with `&` or `<`: escaped on both tabs. Test in Task 6.

---

### Task 1: A drawn seeding in the standings library

**Files:**
- Modify: `src/athc/fbpro98_standings/playoffs.py`, `src/athc/fbpro98_standings/__init__.py`
- Test: `tests/unit/fbpro98_standings/` (the file that tests `PlayoffRace`), its `README.md`
- Docs: `docs/design/fbpro98_standings.md`

**Interfaces:**
- Produces, exported from `athc.fbpro98_standings`:

```python
@dataclass(frozen=True, slots=True)
class Seeding:
    """One conference in one imagined season, in one of the orders its tiers allow."""
    conference: Conference
    order: tuple[Team, ...]             # every team of the conference, division winners first
    division_winners: tuple[Team, ...]  # one per division with teams, in file order

class PlayoffRace:
    def seeding(self, winners: Sequence[Team], rng: random.Random) -> tuple[Seeding, ...]: ...
        # per conference in file order; same ValueError cases as chances()

def playoff_rounds(lge: LgeFile) -> list[tuple[Sequence[Game], Sequence[UnplayedGame]]]  # already in season.py; export it
```

- [ ] **Step 1: Write the failing tests.** In the style of the existing `PlayoffRace` tests:
  - `test_seeding_of_a_settled_season_is_the_standings_order`: no game left; `order` equals `Standings.conference(conference)` and `division_winners` its division firsts.
  - `test_seeding_draws_every_order_of_a_tier`: an imagined season whose tier holds two level teams; over 200 draws from `random.Random(0)` both orders appear, and no other team moves.
  - `test_seeding_draws_each_division_winner_from_its_first_tier`: two teams level for a division; over 200 draws each wins it at least once, and the winner is always among the first `len(divisions)` of `order`.
  - `test_seeding_agrees_with_chances`: for one imagined season, a team with `chances().berth == 1` is in `order[:places]` in every one of 200 draws, one with `0` never.
  - `test_seeding_rejects_what_chances_rejects` `[P]`: too few winners, a winner not in its game: the same `ValueError` text as `chances`.
  - `test_playoff_rounds_is_exported`.
- [ ] **Step 2: Run them; they fail** (`uv run pytest tests/unit/fbpro98_standings -k "seeding or playoff_rounds"`).
- [ ] **Step 3: Implement.** Share `chances`'s winner checks and `Ranker` build. Per conference: draw each division's winner from `ranker.division_tiers(division)[0]`; `order` is `ranker.order_tiers(winners, DIVISION)` then `ranker.order_tiers(rest, DIVISION)`, each tier shuffled with `rng`.
- [ ] **Step 4: Run them; they pass.**
- [ ] **Step 5: Update `docs/design/fbpro98_standings.md` and the test README, then commit** `fbpro98_standings: one drawn seeding of an imagined season`.

### Task 2: Elo ratings up to a week

**Files:**
- Modify: `src/athc/standings/elo.py`
- Test: `tests/unit/standings/test_elo.py`, `tests/unit/standings/README.md`

**Interfaces:**
- Produces: `ratings(lge: LgeFile, weeks: int | None = None) -> dict[int, float]`: the ratings after the first `weeks` entries of `lge.weeks`; every week when `None`.

- [ ] **Step 1: Failing tests:** `test_ratings_after_no_week_are_the_start` (`weeks=0`: every team 1505.0); `test_ratings_after_one_week` (a two-week league: `weeks=1` equals the ratings of the same league with week 2 unplayed); `test_ratings_after_every_week_is_the_default` (`weeks=len(lge.weeks)` equals `ratings(lge)`).
- [ ] **Step 2: Run; fail.** **Step 3: Implement.** **Step 4: Run; pass.**
- [ ] **Step 5: Commit** `standings: Elo ratings up to a week`.

### Task 3: The shared page frame

**Files:**
- Create: `src/athc/standings/frame.py`
- Modify: `src/athc/standings/html.py`
- Test: `tests/unit/standings/test_frame.py`, `tests/unit/standings/README.md`
- Docs: `docs/design/standings.md` (layout and "The page")

**Interfaces:**
- Produces, in `athc.standings.frame` (moved out of `html.py`, bodies unchanged unless noted):

```python
def style(tabs: Sequence[tuple[str, int | None]], *, groups: bool, extra: Sequence[str] = ()) -> str
    # The <style> block. tabs: each tab's key and its tables' width in pixels (None: no table).
    # The tab selectors are generated from the keys. The League/Conference/Division and
    # button rules appear only with groups. extra: more rule lines, placed just before the
    # glossary rules.
def picks(name: str, prefix: str, choices: Sequence[tuple[str, str]], first: str) -> list[str]
def table(sections: Sequence[tuple[str, Sequence[str]]], groups: Sequence[Sequence[str]],
          group_names: Sequence[str] | None = None) -> list[str]
    # group_names: one name per group ("" for none); with it, each section gets a row above
    # its header row, an empty cell over the team and one cell spanning each group.
def cell_class(column: str, groups: Sequence[Sequence[str]]) -> str
def flat(groups: Sequence[Sequence[str]]) -> list[str]
def text(value: str) -> str
def glossary(items: Sequence[str]) -> list[str]   # the div, heading and list around the <li> lines
def document(title: str, style: str, body: Sequence[str]) -> str  # doctype to </html>, "\n" joined
```

- The standings page passes its `.picture` and `.scenario` rules as `extra`; every other rule stays in the shared block, in today's order.

- [ ] **Step 1: Failing tests** in `test_frame.py`: `test_style_names_each_tab` (keys `a`, `b`: `.pick-a:checked ~ .tab-a` present, `.tab-a table { width: 300px; }` for width 300, no width rule for `None`); `test_style_without_groups_has_no_button_rules`; `test_extra_rules_come_before_the_glossary`; `test_table_group_names_row` (two groups named `ONE`, `""`: a row with `colspan` cells above the header row; without `group_names`, no such row).
- [ ] **Step 2: Run; fail.**
- [ ] **Step 3: Move the code and build `html.py` on it.**
- [ ] **Step 4: Run `uv run pytest tests/unit/standings tests/integration/test_standings.py`; all pass with the goldens untouched** (`git status` shows no change under `tests/integration/expected/`).
- [ ] **Step 5: Update `docs/design/standings.md`, then commit** `standings: page frame in its own module`.

### Task 4: The FPI tab's rows

**Files:**
- Create: `src/athc/fpi/__init__.py`, `src/athc/fpi/power.py`
- Test: `tests/unit/fpi/__init__.py` if the other unit folders have one, `tests/unit/fpi/test_power.py`, `tests/unit/fpi/README.md` (the matrix, as `tests/unit/standings/README.md`)

**Interfaces:**
- Consumes: `athc.standings.elo.ratings(lge, weeks)`, `home_chance`, `START`; `athc.standings.records.rows_of`, `Split`.
- Produces:

```python
POINTS = 25.0   # Elo points to a point of margin (FiveThirtyEight's rule of thumb)

@dataclass(frozen=True, slots=True)
class PowerRow:
    team: Team
    record: Split               # regular season
    fpi: float
    rank: int
    trend: int | None           # rank the week before less rank now; None until two weeks have games
    offense: float
    defense: float
    sos: int | None             # rank, 1 the hardest; None before any game
    remaining_sos: int | None   # None with no regular-season game left

def fpi_of(rating: float) -> float            # (rating - START) / POINTS
def power_rows(lge: LgeFile) -> list[PowerRow]   # in rank order
```

- [ ] **Step 1: Failing tests,** on leagues built in code as `tests/unit/standings/test_race.py` builds them:
  - `test_fpi_of_one_game`: A beats B 24-17, both from 1505: A's `fpi` is `pytest.approx(0.8318, abs=1e-4)`, B's `-0.8318` (shift = 20 × ln 8 × 0.5 = 20.794).
  - `test_offense_and_defense_add_up_to_fpi`: add C beats D 10-3 the same week: A is offense `7.416`, defense `-6.584`; C is `-6.584`, `7.416` (league average 13.5; `abs=1e-3`).
  - `test_rank_ties_keep_file_order`: no game played: ranks 1..N in file order, every `fpi` 0.0, `offense` and `defense` 0.0, `trend` and `sos` `None`.
  - `test_trend_needs_two_weeks_with_games` `[P]`: one week with games: every `trend` is `None`; two weeks: a team that rose two places has `2`, one that fell has a negative number, an unmoved one `0`.
  - `test_sos_ranks_by_opponents_average_fpi`: the team that played the top-rated team is `sos == 1`; an opponent played twice counts twice.
  - `test_remaining_sos`: `None` for every team once no game is left; otherwise rank 1 for the team whose games left are against the best teams.
  - `test_rows_are_in_rank_order`.
- [ ] **Step 2: Run; fail.** **Step 3: Implement.** **Step 4: Run; pass.**
- [ ] **Step 5: Commit** `fpi: the power index rows`.

### Task 5: The Projections tab's rows

**Files:**
- Create: `src/athc/fpi/projections.py`
- Test: `tests/unit/fpi/test_projections.py`, the README matrix

**Interfaces:**
- Consumes: Task 1's `PlayoffRace.seeding`, `Seeding`, `playoff_rounds`; `bracket_of`, `Bracket`, `NoBracket`; `athc.standings.elo`.
- Produces:

```python
SIMULATIONS = 10_000
NO_BRACKET = "The playoff rounds do not form a bracket."

@dataclass(frozen=True, slots=True)
class Projection:
    team: Team
    wins: float                    # wins so far plus each game left's chance
    losses: float
    playoff: Fraction | None       # None without a bracket, as the three below
    division: Fraction | None
    rounds: tuple[Fraction, ...]   # the share playing in each round after the first
    champion: Fraction | None

@dataclass(frozen=True, slots=True)
class Projections:
    rows: tuple[Projection, ...]   # file order
    round_names: tuple[str, ...]   # one per entry of Projection.rounds: "DIV", "CONF", "SB", "RD 2"
    no_bracket: str | None         # why not; None with a bracket

def round_names(rounds: int, conferences: int) -> tuple[str, ...]
def projections_of(lge: LgeFile, *, touchdowns: Iterable[TeamTouchdownRecord] = (), seed: int = 0) -> Projections
    # Raises StandingsError for touchdown records that do not fit the file, with or without a bracket.
```

- [ ] **Step 1: Failing tests:**
  - `test_round_names` `[P]`: 1 round → `()`; 2 rounds, 2 conferences → `("SB",)`; 3, 2 → `("CONF", "SB")`; 4, 2 → `("DIV", "CONF", "SB")`; 5, 2 → `("RD 2", "DIV", "CONF", "SB")`; 3, 1 → `("RD 2", "SB")`.
  - `test_projected_record_is_exact`: one game left between level teams: each gets `wins + 0.5`, `losses + 0.5`; a tie already played is in neither.
  - `test_before_week_one`: every team's `wins == losses == games / 2`; shares sum per column to the places available (playoff shares sum to `places × conferences`, champion shares to 1).
  - `test_columns_never_rise`: for every team, `playoff >= rounds[0] >= ... >= champion` (a bracket with no bye).
  - `test_clinched_and_out`: a season with one game left that cannot matter: field teams are `playoff == 1`, the rest `0`.
  - `test_played_playoff_games_are_kept`: regular season over, round 1 played: a round-1 loser has `rounds[0] == 0`, a winner `1`.
  - `test_after_the_final`: the champion is `1` in every column, the runner-up `0` in `champion` and `1` in the last of `rounds`.
  - `test_round_partly_named_is_paired_from_the_seeds`: a later round with one team still `None`: no error, shares sum to 1.
  - `test_named_field_overrides_the_standings`: as the standings race test of that name.
  - `test_byes_skip_the_first_round`: a six-place bracket with two byes: seeds 1 and 2 are `rounds[0] == playoff`.
  - `test_no_bracket` `[P]`: no playoff games; rounds that do not split between the conferences: `no_bracket` holds the reason, every share is `None`, `rounds` empty, `wins` and `losses` still set.
  - `test_same_seed_same_shares`, and `test_ill_fitting_touchdowns_raise` (with and without a bracket).
- [ ] **Step 2: Run; fail.**
- [ ] **Step 3: Implement** as the spec's "The seasons drawn" says. Check the rounds once before drawing. With no regular-season game left, seed once.
- [ ] **Step 4: Run; pass.**
- [ ] **Step 5: Commit** `fpi: the projections from drawn seasons`.

### Task 6: The page

**Files:**
- Create: `src/athc/fpi/html.py`; export `page`, `power_rows`, `projections_of` and the row classes from `src/athc/fpi/__init__.py`
- Test: `tests/unit/fpi/test_html.py`, the README matrix

**Interfaces:**
- Consumes: Task 3's frame, Task 4's `PowerRow`, Task 5's `Projections`.
- Produces: `page(league: str, lge: LgeFile, power: Sequence[PowerRow], projections: Projections) -> str`.

- [ ] **Step 1: Failing tests,** mirroring `tests/unit/standings/test_html.py`:
  - `test_two_tabs_css_only`: FPI first, then Projections, switched by the frame's radio buttons; no `<link>`; exactly one `<script>`, inline (no `src`), at the end of `<body>`.
  - `test_cells_carry_their_sort_values`: every cell of both tabs has `data-sort` with its exact value, not the rounded text: FPI, OFF, DEF as floats; RK, SOS, REM SOS as the rank; TREND as the change (`0` for no change); W-L-T as its W-L-T %; PROJ W-L as the projected wins; each share as a number; a `--` cell has no `data-sort`. TEAM sorts by its text.
  - `test_headers_say_which_end_comes_first` `[P]`: `data-first="desc"` on FPI, TREND, OFF, DEF, W-L-T, PROJ W-L and every percent; `"asc"` on TEAM, RK, SOS, REM SOS. Every header has `tabindex="0"`.
  - `test_page_opens_sorted`: `aria-sort="descending"` on FPI (FPI tab) and PROJ W-L (Projections), on no other header.
  - `test_heading_and_title`: `PNFL Football Power Index 2049` on both tabs and in `<title>`.
  - `test_fpi_columns_and_groups`: `W-L-T`, `FPI`, `RK`, `TREND`, `OFF`, `DEF`, `SOS`, `REM SOS`; the `POWER INDEX` and `RANKS` row; the team column headed `TEAM`.
  - `test_projection_columns_follow_the_rounds` `[P]`: `round_names` `("CONF", "SB")` gives `PROJ W-L`, `PLAYOFF%`, `WIN DIV%`, `MAKE CONF%`, `MAKE SB%`, `WIN SB%`; `("DIV", "CONF", "SB")` adds `MAKE DIV%`; `("RD 2", "SB")` gives `MAKE RD 2%`.
  - `test_no_bracket_shows_the_reason`: only `W-L-T` and `PROJ W-L`, and the reason in a `<p>` heading the tab.
  - `test_cell_formats`: `13-1-0`; `8.7`, `-0.5`; a value of `-0.04` prints `0.0`; trend `2` is `&uarr;2` with class `up`, `-1` is `&darr;1` with class `down`, `0` and `None` are `--`; a `None` rank is `--`; `12.6-4.4`; shares `100.0`, `37.2`, `0.0` (a share of `0.37249` prints `37.2`, `0.3725` prints `37.3`: round half up, exactly).
  - `test_orders`: FPI tab in rank order; Projections by wins, most first, level teams by rank.
  - `test_tables_as_wide_as_their_columns`, `test_number_columns_one_width`, `test_w_l_t_one_width_on_both_tabs`, `test_no_group_buttons_no_marks`.
  - `test_note_and_glossaries`: the spec's note under each table; each tab's glossary lists exactly its columns.
  - `test_names_are_escaped`: a team named `A&M <B>`.
- [ ] **Step 2: Run; fail.**
- [ ] **Step 3: Implement.** Glossary meanings: ESPN's own lines, word for word and in its capitals, wherever they hold, with the league's name where ESPN writes NFL (`_MEANINGS` in `fpi/html.py`); each column's header shows its line as a tooltip. Trend colors: up `#094`, down `#d00`, none `#6c6d6f`. Sorting is the spec's "Sorting" section: one inline script in `fpi/html.py`, plain JavaScript with no library, that sorts a table's team rows by `data-sort` (TEAM by text), keeps `--` last and level rows in their opening order, reverses on a second click, moves `aria-sort` and the arrow, re-shades every second row, and answers Enter and Space. The frame and the standings page get no script.
- [ ] **Step 4: Run; pass.**
- [ ] **Step 5: Commit** `fpi: the page`.

### Task 7: The command

**Files:**
- Create: `src/athc/cli/_page.py`, `src/athc/cli/fpi.py`, `tests/integration/test_fpi.py`, goldens `tests/integration/expected/fpi_*.html`
- Modify: `src/athc/cli/standings.py` (calls `_page.py`; its behavior, help, messages and tests do not change), `docs/design/architecture.md` (the `cli/` tree), `pyproject.toml` (`fpi = "athc.cli.fpi:fpi"`, in the list's order), `tests/integration/test_cli_help.py`, `tests/integration/test_cli_root.py`, `tests/integration/README.md`

**Interfaces:**
- Consumes: `athc.fpi.page`, `power_rows`, `projections_of`; everything `cli/standings.py` imports.
- Produces: the Click command `fpi`, and `src/athc/cli/_page.py`, the steps `cli/standings.py` and `cli/fpi.py` share, moved out of `cli/standings.py` and written once:

```python
PAGE_EXTENSIONS = (".html", ".htm")

def page_output(*, dash: bool) -> Callable[[click.Context, click.Parameter, str | None], str | None]
    # The Click callback for OUTPUT: today's `_page` check; '-' passes only with dash.

@dataclass(frozen=True, slots=True)
class LeagueSeason:
    name: str                                  # the league's name
    dat: Path                                  # <folder>/<name>.dat, for the FAIL line
    lge: LgeFile
    touchdowns: list[TeamTouchdownRecord]

def read_league_season(league: str | None) -> LeagueSeason
    # load_league_config, the `path` check, read_lge, read_stats, touchdown_records.

@contextmanager
def dat_must_fit(season: LeagueSeason) -> Iterator[None]
    # A StandingsError inside becomes the FileFormatError naming the .dat.

def write_page(html: str, output: str | None, default: Path) -> None
    # resolve_output, create folders, write as text, open in the browser, print the OK line.
```

- Help text, exactly:

```
Usage: athc fpi [OPTIONS] [OUTPUT]

  Show the league's power index and playoff projections.

  Reads the league's .lge and .dat from the folder 'path' names in league.toml.

  The page opens in your browser; an existing one is replaced.
```

  `OUTPUT` help: `.html or .htm file, or a folder (default: fpi.html).` Examples: `athc fpi` and `athc fpi week15.html`.
- `-` gets `Invalid value for 'OUTPUT': must have a .html or .htm extension.`

- [ ] **Step 1: Failing tests** in `test_fpi.py`, one for each row of the `athc standings` matrix in `tests/integration/README.md` that is not about `-` printing, the console text or the removed options: the default name `fpi.html`, a folder, a folder with a dot, no extension, `.html` and `.htm` in any case, other extensions refused, `-` refused, an existing page replaced, missing folders created, the page opened once (never a real browser), `OK <path>: written` and an empty stderr, no league, no `path`, a missing, broken or ill-fitting `.dat`, a missing `.lge`, `--league`. Goldens: 2048's season end, before week 1 and 2049 after week 15, with the full 10,000 seasons. Add `fpi` to the help-screen and root tests wherever `standings` is.
- [ ] **Step 2: Run; fail.**
- [ ] **Step 3: Implement the command, then write the goldens from it.** Before keeping a golden, check its numbers against the unit tests' hand-worked rules on at least three teams (record, FPI from the file's scores, a clinched team at `100.0`).
- [ ] **Step 4: Run the whole suite; pass.** Open one page in the browser and compare it with the standings page side by side: same frame, fonts, shading. Then click every header of both tabs twice and check each order by eye, `--` cells last, the shading following; say in the report that this was done.
- [ ] **Step 5: Commit** `fpi: athc fpi command writes the power index page`.

### Task 8: Docs, usage and packaging

**Files:**
- Create: `docs/design/fpi.md` (the shape of `docs/design/standings.md`), `docs/usage/fpi.txt` (the shape of `docs/usage/standings.txt`)
- Modify: `docs/design/architecture.md` (the tree, the tools list, "Output files"), `docs/README.md` if it lists design or usage files, `README.md`, `docs/usage/README.txt`, `docs/usage/CHANGELOG.txt` (top of UNRELEASED: `- fpi: new athc fpi command writes an ESPN-style power index page: each team's rating and rank, its projected record and its playoff chances`), `STATUS.md` and `WORKLOG.md` (new entries on top), `packaging/athc.iss`, `packaging/sandbox-steps.ps1`, `packaging/release-test.ps1` (wherever `standings` is listed as a command or a usage file, and a page check against the season-end golden beside the standings one)

- [ ] **Step 1: Write `docs/usage/fpi.txt`**: what it shows, usage, arguments, options, examples, each tab's columns in plain words, that `100.0` and `0.0` are rounded and prove nothing (the standings page's marks do), that PLAYOFF% can differ a little from the standings page, exit codes, IF SOMETHING GOES WRONG, SEE ALSO.
- [ ] **Step 2: Write `docs/design/fpi.md`**: how it works, the ratings and each column's rule, the seasons drawn, the page, layout, boundaries (the bracket pairing is only checked against the PNFL's), exit codes, tests.
- [ ] **Step 3: Update the rest.** Read `docs/design/architecture.md` and `docs/design/standings.md` end to end.
- [ ] **Step 4: Search the repository for `standings` and confirm every list of commands or usage files also has `fpi`.**
- [ ] **Step 5: Commit** `docs: athc fpi design, usage and packaging`.

### Task 9: Review and finish

- [ ] **Step 1:** Run the four checks, each on its own; all green.
- [ ] **Step 2:** One fresh reviewer, Opus at high effort, reviews `git diff main...HEAD` against the spec. Fix every finding you agree with, major and minor; commit.
- [ ] **Step 3:** Report back to the parent session: what was built, the checks' results, the seconds the tests add, how long the page takes on the week-15 pair, and every call made without asking. Do not merge.
