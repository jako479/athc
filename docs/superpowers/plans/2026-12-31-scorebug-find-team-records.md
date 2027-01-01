# Scorebug Team Records Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The scorebug knows both teams' records as they were before the game it shows: from the league file, or else from the stadium screen.

**Architecture:** The standings library gives every team's record after a given week. One new module of the scorebug finds the game in the league file and asks the library. The stadium screen is read by template matching, as the team names are, and is only the fallback. Both end as text in two fields of `Display`, which belong to the session that draws the records.

**Tech Stack:** Python 3.13, NumPy, OpenCV, pytest.

**Spec:** [docs/superpowers/specs/2026-12-31-scorebug-find-team-records-design.md](../specs/2026-12-31-scorebug-find-team-records-design.md)

**Already written:** the spec, the pictures in `tests/unit/scorebug/data/records/` with their README, the frame `stadium_ties.png`, and the new lines in `docs/design/game-videos.md`.

## Global Constraints

- The league's records always win over the stadium screen's. An unknown record is `None`, and 0-0 is a record. In `Display` a record is text, and an unknown one is empty.
- Nothing is drawn: `bars.py`, `overlay.py` and `bar_overlay.py` stay as they are. Another session does that.
- League files and `athc.toml` are only read, never written.
- No trouble with the settings or the league file stops the scorebug or changes an exit code.
- HOME and VISITOR swapped, as in 48W19, is not part of this work.
- Limits of the stadium screen, each with a comment on what was measured: a gray of 50, alike 0.8, ahead 0.02 for a pair, 0.01 with the week, 0.03 to overrule the title, 15 games, 2 ties.
- No expected value in an existing test changes to make it pass, except where this plan names it. Anything else that fails is reported with its output.
- Names: no single letters, no "before" for the week's standings; words as in the spec.
- AGENTS.md holds: type hints, 88 columns, comments say why, UTF-8 with CRLF and a final newline in every text file, checked by counting bytes.
- athc is public: nothing in it says where knowledge of the game's inner workings comes from.
- Commits: one short line of about 60 characters starting with `scorebug:`, or `standings:` for Task 1, with no trailers and no mention of any AI tool. Never commit to `main`, never merge, never push.
- Tests: only the files a task names, with `uv run pytest --no-cov <files>`. Never all of them, and none before something has changed. The checks run once, in Task 7.

## Review Focus

1. A title of this season, but the league file is some weeks behind: no record from the file, never one that is too low. Test in Task 3.
2. The live game ends, the league file gets its result, and the score bug is still up: the records stay. Test in Task 6.
3. The league file is being written by the game at the moment it is read: one `WARN`, the stadium screen counts, and the scorebug goes on. Test in Task 3.
4. Another league's video with a title like ours, such as `49W5 Huskies@Trojans`, or two teams that share a city: no record of the wrong team. Test in Task 3.
5. The user leaves the video between the stadium screen and the coin toss and comes back: the records are still there. Test in Task 6.

---

### Task 1: The standings by week

**Files:**
- Modify: `src/athc/fbpro98_lge/model.py`, `src/athc/fbpro98_lge/reader.py` (`_record` goes), `src/athc/fbpro98_standings/__init__.py`
- Create: `src/athc/fbpro98_standings/weeks.py`
- Test: `tests/unit/fbpro98_lge/test_model.py`, `tests/unit/fbpro98_lge/test_reader.py`, `tests/unit/fbpro98_standings/test_weeks.py` (new), `tests/unit/test_slots.py`
- Docs: `docs/design/fbpro98_lge.md`, `docs/design/fbpro98_standings.md` (Usage, API, module layout), both test READMEs

**Interfaces:**

```python
class Record:                                           # athc.fbpro98_lge
    @classmethod
    def of(cls, scores: Iterable[tuple[int, int]]) -> Record: ...   # (scored, allowed) of each game

def weekly_standings(lge: LgeFile, week: int) -> dict[int, Record] | None: ...  # athc.fbpro98_standings
```

`weekly_standings` gives every team's regular-season record as the standings stood after `week`, by `id(team)`. Week 0 is before the first game. A week past the regular season is the whole of it. `None` while any game up to that week is not played yet.

- [ ] **Step 1: Write the failing tests.** `Record.of([])` is `Record(0, 0, 0, 0, 0)`; `Record.of([(24, 24), (10, 3), (0, 7)])` is `Record(1, 1, 1, 34, 34)`. With `real_lge` of `tests/unit/fbpro98_standings/leagues.py`:
  - `PNFL-after-super-bowl.lge` (2047): week 0 is 0-0 for all 18 teams; week 14 has the Broncos 8-5-1, the Steelers 5-8-1 and the Ravens 12-2; week 16, 17 and 19 are the same and equal every `team.record`, with the Broncos 9-6-1.
  - `PNFL-2049-after-week14.lge`: week 14 equals every `team.record`; week 15 and 16 are `None`.
  - Every week of 2047 has as many games for each team as its number.
- [ ] **Step 2: Run them.** `uv run pytest --no-cov tests/unit/fbpro98_lge tests/unit/fbpro98_standings/test_weeks.py tests/unit/test_slots.py`. Expected: the new ones fail.
- [ ] **Step 3: Write both.** The reader's `_records` uses `Record.of`. Export `weekly_standings`.
- [ ] **Step 4: Run them again.** Expected: all pass.
- [ ] **Step 5: Update the four documents, and commit:** `standings: every team's record by week`.

### Task 2: The record, and what a title tells

**Files:**
- Modify: `src/athc/scorebug/display.py`, `src/athc/scorebug/sources.py`, `src/athc/scorebug/scorebug.py` (`find_week` moves out)
- Test: `tests/unit/scorebug/test_sources.py`, `tests/unit/scorebug/test_app.py`, `tests/unit/scorebug/test_chrome_app.py` (only where they name `find_week`), and the file that tests `Display` today

**Interfaces:**

```python
@dataclass(frozen=True)
class Record:                     # athc.scorebug.display
    wins: int
    losses: int
    ties: int = 0
    # str(): "9-2", or "7-6-1" with a tie

class Display:                    # last, in exactly these words: only a stand-in for
    away_record: str = ""         # the fields of the branch that draws the records
    home_record: str = ""

def find_week(video: str) -> int | None: ...      # athc.scorebug.sources, as it is today
def find_season(video: str) -> int | None: ...    # 47 for "47W15 Broncos@Steelers"
```

- [ ] **Step 1: Write the failing tests.** `str(Record(0, 0))` is `0-0`, `Record(9, 2)` is `9-2`, `Record(7, 6, 1)` is `7-6-1`. `find_season`: 47 for `47W15 Broncos@Steelers`, 48 for `48W19-Dolphins@Cardinals`, 45 for `45W Vikings@Cardinals`, `None` for `Broncos @ Vikings`, for `49W123 Broncos` and for the game's own title. The cases of `find_week` move along unchanged.
- [ ] **Step 2: Run them.** Expected: the new ones fail.
- [ ] **Step 3: Write them, run the tests again.** Expected: all pass.
- [ ] **Step 4: Commit:** `scorebug: a team's record, and the season of a title`.

### Task 3: The records from the league file

**Files:**
- Create: `src/athc/scorebug/league.py`, `tests/unit/scorebug/test_league.py`

**Interfaces:**

```python
class TeamName(NamedTuple):
    city: str          # "" if not known
    nickname: str      # in small letters, "" if not known

class LeagueRecords:
    def __init__(self, name: str, folder: Path) -> None: ...
    def find_records(
        self, away: TeamName, home: TeamName, season: int | None, week: int | None
    ) -> tuple[Record, Record] | None: ...        # athc.scorebug.display.Record

def open_league() -> LeagueRecords | None: ...    # from the settings; says its line
```

How `find_records` works:

1. Read the file with `read_lge`. An `AthcError` or an `OSError` is one `WARN` line, once for each text, and the answer is `None`.
2. A season that is not `lge.season % 100`: `None`.
3. Each team: by its nickname, with `OTHER_NAMES` of `teams.py` for the short ones; without one by its city. Exactly one team of the league must fit, or the answer is `None`. Small and capital letters are the same.
4. The game: the two teams, whoever is at home. The weeks are the regular season's, played and not, and then `playoff_rounds`. With a week it must be in that week. Without one it is their first game not played yet, or else their last one.
5. `weekly_standings(lge, week - 1)`, and the two teams' records from it.

`open_league` uses `configured_league` and `load_league_config`:

| Settings | Says | Returns |
| :--- | :--- | :--- |
| A league with a folder | progress `Team records: <folder>\<name>.lge` | `LeagueRecords` |
| No league set | progress `Team records: from the stadium screen, as no league is set.` | `None` |
| An `AthcError`, or no `path` | `WARN`, each line of the error as athc words it (`not_set_line("path")` for the folder) | `None` |

- [ ] **Step 1: Write the failing tests,** with copies of real files from `tests/unit/fbpro98_lge/data` as `PNFL.lge` in the test's own folder, and `make_league` and `write_config` of `tests/conftest.py`:
  - `PNFL-after-super-bowl.lge`, by title: week 15 Broncos at Steelers is 8-5-1 and 5-8-1; week 1 is 0-0 for both; week 16; week 17 Broncos at Dolphins is 9-6-1 and 11-5; week 19 Vikings at Dolphins is the whole season's; week 20 and week 0 are `None`; season 48 is `None`; the two teams in the wrong week are `None`.
  - The same with the teams the other way around: each record stays with its team.
  - Without a title: a pair of `PNFL-2049-after-week14.lge` that plays in week 15 has its records after week 14; a pair that only met in week 3 has those after week 2; a pair of `PNFL-after-round1.lge` that met in the season and plays in round 2 has the whole season's.
  - `PNFL-2049-after-week14.lge` with week 16: `None`, as it is behind.
  - Cities alone: Denver and Pittsburgh are found. `Visitor`, an empty name, and a city of two teams are not: make that one with `dataclasses.replace` or by editing a team's name. `niners` is the 49ers.
  - Huskies at Trojans, and two teams that never meet: `None`.
  - No file, a file cut in half, and one that `read_bytes` refuses with `PermissionError`: one `WARN` each, also when asked twice, and `None`.
  - Each row of the table above, and a broken `athc.toml`.
- [ ] **Step 2: Run them.** `uv run pytest --no-cov tests/unit/scorebug/test_league.py`. Expected: they fail.
- [ ] **Step 3: Write the module, run them again.** Expected: all pass. Nothing else in the scorebug imports `athc.config`, `fbpro98_lge` or `fbpro98_standings`.
- [ ] **Step 4: Commit:** `scorebug: team records from the league file`.

### Task 4: The records from the stadium screen

**Files:**
- Modify: `src/athc/scorebug/video/toss.py`
- Create: `src/athc/scorebug/video/records.py`, `tests/unit/scorebug/test_records.py`
- Test: `tests/unit/scorebug/test_toss.py`

**Interfaces:**

```python
# toss.py. x, y, width and height in the game's own pixels, the visitors' first.
RECORD_PLACES = ((516, 76, 88, 24), (37, 397, 88, 24))
RECORD_GRAY = 50
def cut_records(frame: Image, picture: Picture) -> tuple[Image, Image]: ...

# records.py
MOST_GAMES, MOST_TIES = 15, 2
SURE, PAIR_LEAD, WEEK_LEAD, OVERRULES = 0.8, 0.02, 0.01, 0.03
WIDTH = 76      # of the page that a record is laid out on
LAST_WEEK, LAST_PLAYOFF_WEEK = 16, 19
def read_records(away: Image, home: Image, week: int | None) -> tuple[Record | None, Record | None]: ...
```

How `read_records` works, with `assemble`, `lay_out` and `likeness` of `template_matching.py`, `Font.CITY` and the spacings 4 and 2 (`CITY_SPACINGS`):

1. A week of 17 to 19: both `None`, and nothing is compared.
2. Every record's likeness to each of the two pictures. The pages are laid out once and kept (`@cache`).
3. **The pair.** A record's score for its team is its own likeness plus the best likeness of the other team among the records with as many games. The record with the best score is read. Its lead is how far it is ahead of that team's next one. The pair is sure if both likenesses are at least `SURE` and both leads at least `PAIR_LEAD`.
4. **A week of 1 to 16.** Only records with `week - 1` games are left, and each team's best one counts by itself: at least `SURE`, and at least `WEEK_LEAD` ahead of its next one. In week 1 there is no next one. But if the pair is sure, has another number of games, and both of its leads are at least `OVERRULES`, the pair counts.
5. Any other week, or none: the pair if it is sure, else both `None`.

- [ ] **Step 1: Write the failing tests:**
  - Every picture of `data/records` but the playoff one, with its week: both records as its name says. Without the week: the same for every quality but 144p, and at 144p the right records or `None`, never another one.
  - The playoff picture: 0-0 for both without a week, `None` for both with week 17 and 19, and 0-0 with week 1. Week 0 and 20 count as no week.
  - `cut_records` on `stadium`, `stadium_halftime`, `stadium_3com` and `stadium_ties` at 0.7, 1, 1.5 and 2.25 of their size: 1-0 and 0-1, the same, 9-2 and 6-5, 8-5-1 and 5-8-1, with the week (2, 2, 12, 15) and without it. In the bad stream of `conftest.py`, with the week. Each picture is 88 x 24, `uint8`, and nothing in it is darker than 50.
  - Drawn records, as `test_names.py` draws a team: every digit at each place, 12-2, 1-11, 15-0 and 7-6-2. 8-8, which has 16 games, and 5-5-3 are not read as themselves and raise nothing.
  - A wrong week in the title: `stadium_3com` with week 5 still reads 9-2 and 6-5.
  - Two drawn records with a different number of games, without a week: never read as what they are.
  - Each of the four limits at the limit and 0.001 past it, with `likeness` replaced.
  - Both places with only the photo in them: `None` for both.
- [ ] **Step 2: Run them.** `uv run pytest --no-cov tests/unit/scorebug/test_records.py tests/unit/scorebug/test_toss.py`. Expected: the new ones fail.
- [ ] **Step 3: Write both, run them again.** Expected: all pass. If a real picture does not read as it should, stop and report its numbers; change no limit.
- [ ] **Step 4: Commit:** `scorebug: team records from the stadium screen`.

### Task 5: The screen's records stay with the game

**Files:**
- Modify: `src/athc/scorebug/video/reader.py`, `src/athc/scorebug/video/watcher.py`, `src/athc/scorebug/video/chrome.py`
- Test: `tests/unit/scorebug/test_toss.py`, `tests/unit/scorebug/test_reader.py`, `tests/unit/scorebug/test_watcher.py`, `tests/unit/scorebug/test_chrome_watcher.py`

**Interfaces:**

```python
class GameReader:
    week: int | None = None                  # of the video's title
    away_record: Record | None = None        # from the stadium screen
    home_record: Record | None = None
    has_record: bool                         # property: either one is known

class Watcher:
    has_record: bool                         # property, with the lock, as `display`
```

- `_see_teams` also reads both records, with a `TextReader` of their own, so that a still screen is read once. A record that is `None` takes nothing back. `display` hands both on as text: `None` becomes `""`, and `Record(0, 0)` becomes `"0-0"`.
- `Watcher` reads a frame at three places: `take`, `find_and_read`, and `ChromeWatcher._search`. All three go through one method, which first gives the game the week of `self.video` and `clock.measures`, as `take` does today.
- [ ] **Step 1: Write the failing tests:**
  - `stadium_ties` and then a score screen: the display has `"8-5-1"` and `"5-8-1"`. A score screen alone: both are `""`. One record known alone: its text and one `""`. 0-0 is `"0-0"`.
  - A stadium screen whose records cannot be read, after one that could: the records stay. Another sure record replaces them.
  - The same still screen twice: `read_records` is called once. One digit changed: it is called again.
  - The title `47W17 Broncos@Dolphins`: both stay `None`. The week is there for all three ways in.
  - The main menu and the question whether to save forget both, and `new_game` with a game from before brings them back.
- [ ] **Step 2: Run the four files.** Expected: the new ones fail.
- [ ] **Step 3: Write it, run them again.** Expected: all pass.
- [ ] **Step 4: Commit:** `scorebug: a game keeps its teams' records`.

### Task 6: The league file first

**Files:**
- Modify: `src/athc/scorebug/app.py`, `src/athc/scorebug/scorebug.py`
- Test: `tests/unit/scorebug/test_app.py`

**Interfaces:**
- `App.league: LeagueRecords | None`, set by `open_league()` in `App.run`, right after the lines about the shortcuts. Every `Scorebug` gets it as `league`, `None` by default.
- `Scorebug._find_league_records(source: Watcher, display: Display) -> tuple[Record, Record] | None`: asks the league once for each game and pair of teams, and keeps the answer, `None` too, until the game or a team's name is another one.
- `_show` puts them into the `Display` where it puts the week and the nicknames: both from the league, as text, or else both as the stadium screen had them.
- `_keep_game` also keeps a game with `has_record`. `FakeWatcher` in the tests gets `has_record = False`.

- [ ] **Step 1: Write the failing tests:**
  - The league has an answer, and the stadium screen other records: the league's show. It has none: the screen's show. No league: the screen's. Each is text in the display: 0-0 is `"0-0"`, and one that nobody knows is `""`, also for one team alone.
  - 200 updates of one game ask the league once. Another video, another game in the same window, and a nickname that becomes known ask it again.
  - The league's answer changes while the game stays: what shows does not change.
  - Two windows with different games each have their own records.
  - A game with a record and no score is there again after another video. One with neither is not kept.
  - A start with a league, without one, and with a broken `league.toml`: the line of Task 3 after the shortcuts, and the scorebug runs.
- [ ] **Step 2: Run the file.** Expected: the new ones fail. Tests that list every line of a start get the one new line.
- [ ] **Step 3: Write it, run them again.** Expected: all pass.
- [ ] **Step 4: Commit:** `scorebug: records from the league file first`.

### Task 7: Documents, review and checks

- [ ] **Step 1: The documents.** Read `docs/design/scorebug.md` end to end and change what is no longer true. At least: the steps of the stadium screen, what comes from the league file, the start line, the files, the boundaries (`athc.toml` and the league file are read now), the time it costs, and the limits. `docs/usage/scorebug.txt`: where the records come from, and `athc config set league` and `path`. `STATUS.md` and `WORKLOG.md` at the top of their sections. `TODO.md`: the entry on the standings from the stadium screen goes, and the one on the league files becomes `scorebug: playoff seed from the league files`. `tests/unit/scorebug/README.md`, with its number of tests. No changelog entry. Commit: `scorebug: documents for the teams' records`.
- [ ] **Step 2: The review.** One fresh reviewer, on Opus at high effort, checks the whole branch against the spec and this plan. Fix every finding you agree with, major or minor, with a test where behavior changes.
- [ ] **Step 3: The tests the change affects, once:** `uv run pytest --no-cov tests/unit/scorebug tests/unit/fbpro98_lge tests/unit/fbpro98_standings tests/unit/test_slots.py tests/integration/test_scorebug.py tests/integration/test_standings.py`. If one fails, find the cause and run only that one again.
- [ ] **Step 4: The checks, once each:** `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`.
- [ ] **Step 5: Count the bytes** of every text file the branch changed: CRLF only, and a final newline. Commit what is left.
- [ ] **Step 6: Report:** the commits, the results of the tests and checks, what the reviewer found and what became of it, and everything that is not done or not verified.
