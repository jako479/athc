# fbpro98-lge

Library for reading the conferences, divisions, teams, rosters and games from a Front Page Sports Football Pro '98 league (`.lge`) file.

## Features

- `.lge` reader for every league size, stock and custom (8 to 30 teams), chunks nested or grouped by kind
- Conference names, each conference's division names, each division's teams
- The season's year: the base year plus the seasons played
- Team name, nickname and official name, as on the game's Team Settings screen, and the stadium type
- Each team's roster: its players by `.pyr` id with their jersey numbers, in the roster screen's four status groups (Assigned, Open Active, Open Inactive, Injured Reserve) and slot order, the Training Camp table, and the draft strategy ranks and rating weights kept as read
- Which team holds a player (`team_of`)
- Each team's regular-season record: W-L-T, points for, points against
- The played games: each regular-season week's and each playoff round's, with the winner and loser and whether it went to overtime
- The games left: each regular-season week's with its teams, and each playoff round's with its teams once the game sets them
- A mutable model with `validate()`, which checks every roster rule the spec states before an edit is written back
- Unmasks the team and roster chunks while reading
- In-memory parser (`parse_lge`)

## Setup

```bash
uv sync
```

## Usage

```python
from athc.fbpro98_lge import read_lge

lge = read_lge("PNFL", r"E:\SIERRA\FbPro98")     # reads PNFL.lge in that folder
lge.season                                       # 2049: base year 1998 + 51 seasons played

for conference in lge.conferences:
    print(conference.name)                       # "" in PNFL.lge
    for division in conference.divisions:
        print(division.name)                     # "East"
        for team in division.teams:              # in file order
            team.official_name                   # "Jacksonville Jaguars"
            team.record                          # Record(wins=5, losses=1, ties=0, points_for=164, points_against=112)

denver = lge.teams[4]
denver.roster.assigned[0]                        # RosterPlayer(player_id=6283, jersey=6): first on the depth chart
denver.roster.players                            # every player, in slot order
lge.teams[0].roster.open_inactive[6]             # None: Jacksonville's slot 53 is empty
denver.roster.training_camp[0]                   # the QB row: AC, AG, DI, EN, HA, IN, SP, ST percentages
lge.team_of(6283) is denver                      # the team whose roster holds that .pyr id

lge.weeks[0]                                     # week 1's played games
lge.playoffs[-1][0].winner                       # the champion, once the last round is played
lge.unplayed_weeks[15]                           # week 16's games not played yet
lge.unplayed_playoffs[0]                         # round 1's games not played yet, teams once set
lge.unplayed_games                               # 0 after the last playoff game
```

`parse_lge(buffer)` is the bytes-in entry point; `read_lge` builds the path from the league name and its folder and wraps file I/O.

## API

- `read_lge(league, league_dir)` reads `<league_dir>/<league>.lge` and returns an `LgeFile`; `parse_lge(buffer, path)` parses raw bytes, `path` only naming the source in errors (`<path>: <reason>`).
- `LgeFile.conferences` → `Conference.name`, `Conference.divisions` → `Division.name`, `Division.teams` → `Team`, all in file order. Walking them in order gives the team numbers 1..N that key the other league files.
- `LgeFile.base_year` (the first season's year), `LgeFile.seasons_played` (seasons completed), `LgeFile.season` (the two added).
- `Team.name` ("Team Name"), `Team.nickname`, `Team.official_name` (the two joined by a space; just the one present when the other is empty), `Team.record`, `Team.roster`, `Team.stadium_type` (`0` grass and outdoors, `1` turf and outdoors, `2` turf and indoors).
- `Record`: `wins`, `losses`, `ties`, `points_for`, `points_against`, `games`, `point_differential`. Only regular-season games marked played count. `Record.of(scores)` counts one from a team's games, each as what it scored and what it allowed.
- `Roster`: `team_number` (the chunk's own, in clear); `assigned` (34 slots), `open_active` (12), `open_inactive` (7) and `injured_reserve` (10), the roster screen's status groups, each a list in slot order holding a `RosterPlayer` or `None` for an empty slot; `draft_strategy_ranks` (the 10 draft strategy ranks at 0xBD, as read: one rank, 0-9, per strategy); `training_camp` (8 rows in the Training Camp screen's group order QB, RB, REC, OL, DL, LB, DB, P/K, each row 8 percentages in `.pyr` ratings order AC, AG, DI, EN, HA, IN, SP, ST; all zero when camp was never set up or has already run); `rating_weights` (the 60 rating-weight bytes at 0x107, as read: 15 positions by 8 four-bit weights); `players` (every player, in slot order across the four groups). Depth is not stored: a position's depth is its rank among same-position players in slot order across `assigned` then `open_active`, the position coming from the `.pyr` (see the spec, section 6).
- `RosterPlayer`: `player_id` (the `.pyr` id, 1-65535), `jersey` (jersey number).
- `LgeFile.team_of(player_id)`: the first team in file order whose roster holds the id, else `None`.
- `LgeFile.validate()`: raises `ValueError` on the first roster rule broken, in file order, naming the team by its file-order number, the place as the game's screens name it (status groups with slots counted from 1, camp groups and ratings) and the field (`team 5: roster: Assigned slot 4: player_id: Must be 1-65535, got 65536`, `team 5: roster: training camp: QB: AC: Must be 0-100, got 101`). Checks: `team_number` fits a u16; each status group has its 34, 12, 7 or 10 slots; each player's `player_id` is 1-65535 and `jersey` fits a u8; `draft_strategy_ranks` is 10 bytes; `training_camp` is 8 rows of 8 percentages 0-100, each row totalling at most 100; `rating_weights` is 60 bytes. Names and games are not checked. The reader does not call it: a file's roster fields are fixed-size, so only the training camp percentages could fail, and a tool that never looks at rosters should not be refused its league over them; whether the game would refuse such a file is untested, and no sampled file has one.
- `LgeFile.teams`: every team in file order.
- `LgeFile.weeks`: each regular-season week's played games; `LgeFile.playoffs`: each playoff round's.
- `LgeFile.unplayed_regular_games`: how many regular-season games are not played yet; `LgeFile.unplayed_weeks`: each regular-season week's games not played yet, one list per week as `weeks`; `LgeFile.unplayed_playoffs`: each playoff round's games not played yet, one list per round as `playoffs`; `LgeFile.unplayed_games`: both together.
- `Game`: `home`, `home_score`, `away`, `away_score` (the file's teams), `overtime` (the schedule's overtime byte is 1), `winner` and `loser` (None on a tie).
- `ScheduledGame`: `home`, `away`, a regular-season game not played yet; the schedule names both teams from the start.
- `UnplayedGame`: `home`, `away`, each the file's team or `None` until the game sets it: round 1's once the regular season is over, a later round's as the round before it is played.
- A name is the text up to its NUL, or the whole field when it has none; an empty name is `""`.
- `InvalidLgeError`: empty file, a chunk header cut short, a chunk running past the end, a chunk other than the one expected next, a chunk of the wrong size, a name byte the Windows ANSI code page lacks, a schedule cut short or followed by data, data after the schedule, or a played game, a regular-season game not played yet, or a playoff game not played yet, naming a team outside 1..N (a team not set yet is 0xFF). The first problem in file order is reported.

## Testing

```bash
uv run pytest
```

## How it works

### Module layout

```
src/athc/fbpro98_lge/
├── __init__.py    # public API re-exports
├── model.py       # LgeFile, Conference, Division, Team, Record, Game, ScheduledGame, UnplayedGame, Roster, RosterPlayer; validate()
├── schema.py      # chunk tags, sizes, field offsets, the roster layout, mask factor, schedule layout
└── reader.py      # read_lge / parse_lge; InvalidLgeError
```

The model nests teams in divisions and divisions in conferences, the way the file's chunk tree does, in mutable dataclasses with list fields, edited by assignment ([architecture.md](architecture.md#file-libraries)); the library has no writer, but each roster is kept whole, its draft strategy ranks and rating weights as read, so one could write the chunk back (but for an empty slot's jersey byte, dropped on read and 0 in every sampled file), and `LgeFile.validate()` checks the roster rules the spec states before an edit is written back; the reader does not call it. Each team carries its record and its roster. The file's games hang off `LgeFile`, the played ones by regular-season week and by playoff round, and the ones not played yet by week and by round, each naming the file's own team objects. A team is found by identity (`id(team)`), never by value: a mutable model is not hashable, and two teams can look the same.

### What this package does

- Reads any league's `.lge`, stock or custom, into a typed model in file order.
- Knows the `.lge` extension: `read_lge(league, league_dir)` reads `<league_dir>/<league>.lge`.
- Walks the chunks in order with one small cursor (`_Chunks`): each chunk must be the one the tree expects next and the size the spec gives; the conference, division and team counts drive the walk.
- Reads both chunk orders: nested (each team followed by its roster) and grouped by kind (every conference, division, team, then roster). A first team chunk followed by another team chunk means grouped; roster k pairs with team k either way.
- Unmasks each team chunk with its clear team number, and each roster chunk with its own clear u16 team number, which is not checked against the team's.
- Reads each roster's 63 slots at the spec's offsets into the four status groups the screen shows (slots 1-34, 35-46, 47-53, 54-63), an id of 0 as an empty slot whatever its jersey byte, then the draft strategy ranks, training camp and rating weights.
- Reads the schedule after the tree: every played game, regular season or playoff, must name teams 1..N; the regular-season ones tally each team's record; the unplayed regular-season ones are kept with their teams, which must be 1..N too, and counted; the unplayed playoff ones are kept with their teams, 1..N or 0xFF for a team not set yet. Nothing may follow it, so a tree with more parts than its counts say is caught.
- Reads a roster whatever its training camp bytes: the other roster fields are fixed-size, so nothing else could break a rule, `validate()` is for an edit or a future write, and whether the game would refuse such a file is untested (no sampled file has one).

### What this package does NOT do

- Read any other field: league settings, ids, abbreviations, colors, the schedule's weeks played.
- Decode a roster's draft strategy ranks or rating weights (both stay bytes, as read), or know the depth-chart groups (QB, RB, REC, ...) the spec observed in one file.
- Check names or games in `validate()`: the library writes nothing, and only the rosters are kept whole.
- Refuse a file over a training camp rule: a tool that never looks at rosters is not refused its league.
- Count playoff games in the records, or rank teams: the standings library ([fbpro98_standings.md](fbpro98_standings.md)) does.
- Write `.lge` files.
- Know where a league's files are; the caller supplies the folder.

See [formats/lge.md](../formats/lge.md) for the format.

### Testing

- `tests/unit/fbpro98_lge/test_reader.py` — real fixtures for every league size and both chunk orders, a season's weekly files for records and games, the games not played yet with their teams, regular season and playoff, the season year of three seasons' files, stadium types and overtime games, Denver's and Jacksonville's rosters and every file's roster numbering, built bytes for each check and limit.
- `tests/unit/fbpro98_lge/test_model.py` — nesting, official name, records and a record counted from scores, games, the games left, `players`, `team_of` and `validate()` at each limit and one past it, on built files.

Fixtures in `tests/unit/fbpro98_lge/data/` are real game files.
