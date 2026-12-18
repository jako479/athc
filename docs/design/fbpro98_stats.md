# fbpro98-stats

Library for reading a Front Page Sports Football Pro '98 league's stats file (`.dat`).

## Features

- Player stats for the last game, the season and the career
- Team stats, and what each team's opponents did against it, for the last game and the season
- Honors: Players of the Game and of the Week, the All-Pro team, Coach of the Year, awards, Hall of Fame points and nominees
- A team's touchdowns, scored and allowed (`TeamStats.touchdowns`)
- Records grouped by player or team, in id order
- In-memory parser (`parse_stats`)

## Setup

```bash
uv sync
```

## Usage

```python
from athc.fbpro98_stats import read_stats

stats = read_stats("PNFL", r"E:\SIERRA\FbPro98")   # reads PNFL.dat in that folder

stats.player_season[4037].passing          # Passing(attempts=615, yards=4386, ...)
stats.team_season[3].rushing.touchdowns    # 18
stats.team_season[3].touchdowns            # 41, every kind the team scored
stats.opponents_season[3].rushing          # what team 3's opponents ran for
stats.opponents_season[3].touchdowns       # 41, every kind the team allowed
stats.coach_of_the_year                    # 7, a team number
stats.awards[-1].kind                      # AwardKind.ROOKIE_OF_THE_YEAR
```

The values shown are the PNFL's after week 16 of 2047. Ids stay numbers: player ids from the `.pyr`, team numbers from the `.lge`. `parse_stats(buffer)` is the bytes-in entry point; `read_stats` builds the path from the league name and its folder and wraps file I/O.

## API

- `read_stats(league, league_dir)` reads `<league_dir>/<league>.dat` and returns a `StatsFile`; `parse_stats(buffer, path)` parses raw bytes, `path` only naming the source in errors (`<path>: <reason>`).
- `StatsFile`: one dict per block, id to stats (`player_last_game`, `player_season`, `player_career` to `PlayerStats`; `team_last_game`, `team_season`, `opponents_last_game`, `opponents_season` to `TeamStats`), then the honors: `players_of_the_game`, `all_pro`, `coach_of_the_year` (a team number) and `awards`, the honors lists. Every field defaults to empty, so an empty `.dat` is `StatsFile()`. Every class is a mutable dataclass, edited by assignment ([architecture.md](architecture.md#file-libraries)); the library has no writer yet.
- `PlayerStats`, `TeamStats`: one field per category, `None` where the file has no record, never a zero object, so a writer can tell an insert from a change. A one-value category is an `int`.
- `TeamStats.touchdowns`: every touchdown the block's records count: rushing, passing, interception returns, punt returns, kick returns and fumble recoveries; a category with no record counts 0; receiving is left out, since a passing touchdown is a receiving touchdown and the receiving record repeats the count. In a team's own block that is what it scored, in its opponents' block what it allowed.
- Stat classes, values in the spec's order: `ExtraPoints`, `FieldGoals` (`long` and five `FieldGoalRange(made, attempts)`), `Rushing`, `Passing`, `Receiving`, `Interceptions`, `Punting`, `PuntReturns`, `KickReturns`, `FumbleRecoveries`, `TwoPointConversions`; player only `HallOfFamePoints`, `HallOfFameNominee`; team only `FirstDowns`, `Downs`, `GameDetails`.
- Honors: `PlayerOfTheGame` (`game` from 0, `None` for the Player of the Week), `AllProPick`, `Award` with its `AwardKind`.
- `InvalidStatsError`: the first problem found. A database problem comes first, in the database layer's words: shorter than the 140-byte header; file end not the size less one; record size not 20; used end below the header's last byte, not whole slots, or past the file end; a type and id seen before, in slot order; entries not the live slots. Then, per record in slot order, a type that is not a stats type or an honor id that does not decode.

| Category | `PlayerStats` | `TeamStats` |
| ---: | :--- | :--- |
| 0-13 | `extra_points`, `field_goals`, `rushing`, `passing`, `receiving`, `interceptions`, `punting`, `punt_returns`, `kick_returns`, `fumbles`, `fumble_recoveries`, `sacks`, `safeties`, `tackles` | the same |
| 14 | `hall_of_fame_points` | `first_downs` |
| 15 | the honors, in `StatsFile` | `downs` |
| 16 | `penalties` (last game), `hall_of_fame_nominee` (career) | `game_details` |
| 17 | `two_point_conversions` | `two_point_conversions` |

## Testing

```bash
uv run pytest
```

## How it works

### Module layout

```
src/athc/fbpro98_stats/
├── __init__.py        # the library's API: read_stats, parse_stats, the model, InvalidStatsError
├── ctree/             # the database layer: the file as a header and raw records; no football knowledge
│   ├── __init__.py    # DataFile, Header, Record, InvalidDataFileError, parse_data_file, read_data_file
│   ├── schema.py      # header offsets, the record struct, the deleted mark
│   ├── model.py       # Header, Record, DataFile
│   └── reader.py      # parse_data_file / read_data_file
└── football/          # the football layer: the named stats and the game's rules about them
    ├── __init__.py
    ├── schema.py      # block bases, categories, honor ids, award codes, field goal ranges
    ├── model.py       # StatsFile, PlayerStats, TeamStats (and its touchdowns), the stat and honor classes, AwardKind
    └── reader.py      # read_stats / parse_stats; stats_of(DataFile); InvalidStatsError
```

Built for the standings' net-touchdowns tie-breaker, which needs touchdowns the `.lge` lacks; a writer for stat corrections can build on it.

The file is a FairCom c-tree Plus database of 20-byte records keyed by type (block + category) and id, in no order. Two layers read it. The database layer, `ctree/`, knows nothing of football: it checks the header, walks the slots from 140 to the used end, skips deleted ones (first byte `0xFF`), rejects a type and id seen before, and hands back the header and the live records in slot order (`DataFile`, `Header`, `Record`). The football layer, `football/`, gives the records their meaning: `stats_of` files each record under its block and id by its type and decodes its values; category 15 player records go to the honors. `parse_stats` and `read_stats` run the two layers in turn. Dicts and lists come out in id order, the `.idx` order, since the game reuses deleted slots. A database problem reaches the caller as an `InvalidStatsError` in the database layer's words, so no `ctree` type leaves the library.

The football layer also holds the one rule the model applies, `TeamStats.touchdowns`: which categories hold a touchdown, and that passing and receiving are one count. The tests pin that passing and receiving touchdowns agree for every team in both season blocks, in the 2047 files and the week-16 files of 2044, 2045, 2046 and 2048, and that six points a touchdown plus extra points, two-point conversions, field goals and safeties give the `.lge`'s points for and against after week 1 of 2047. The same points check on the week-16 files of 2044-2048, made when the net-touchdowns step was designed, found the same, apart from the game's own known slips (a touchdown in 2047, two points in 2048).

### What this package does

- Reads every record of a `.dat` into a typed model.
- Reads values signed, as the game shows them: a total past 32,767 reads negative. Field goal ranges and the game score are split from the unsigned 16 bits, each byte 0-255.
- Leaves out leftover memory (the values past a category's last one, and the nominee's value 0) and punting's value 3, touchdowns, always 0.
- `GameDetails`: opponent and score are the team's own, in its opponents' blocks too: the last game's, or in season blocks the latest regular-season game's; the other values are the block's own.
- `HallOfFameNominee.year_elected` is `None` while the file holds 0.
- Decodes the honor ids:
  - Player of the Game: `game` is id − 1; id 99 is the Player of the Week.
  - All-Pro: id = (position + 1) + conference × 16 + pick × 256; id 4096 is the Coach of the Year.
  - Award: id = code + (year mod 100) × 256; codes 90 MVP, 91 and 93 offensive and 92 and 94 defensive player of the year (conference 0, then 1), 99 rookie of the year; `year` keeps the file's two digits.
- Validates the header and each record (the checks above).
- Adds up a team's touchdowns (`TeamStats.touchdowns`), own and allowed.

### What this package does NOT do

- Read or write the `.idx`; a scan of the slots finds every record.
- Write the `.dat` (a later writer, for stat corrections).
- Add anything up beyond a team's touchdowns: no totals, net touchdowns or points; the caller does that.
- Name players or teams, or check ids against the `.pyr` or `.lge`.
- Follow the deleted-slot list, or read the header beyond the six fields `Header` keeps.

See [formats/stats.md](../formats/stats.md) for the format.

### Testing

The test folders mirror the layers:

- `tests/unit/fbpro98_stats/ctree/test_reader.py` — the database layer: real 2047 PNFL files' header fields and slots against the bytes, every check at its limit and one past it from built bytes.
- `tests/unit/fbpro98_stats/football/test_reader.py` — the football layer: real PNFL files, the 2047 season's (checked against their `.lge`) and the week-16 files of 2044-2046 and 2048 (passing and receiving touchdowns agree in every one), every category and honor from built records, the football checks at their limits, and through `parse_stats` what the bytes add: deleted slots, signed values, the path, a database problem's error.
- `tests/unit/fbpro98_stats/football/test_model.py` — `TeamStats.touchdowns`: each category alone, all six, receiving left out, no records.

Fixtures in `tests/unit/fbpro98_stats/data/` are real game files; the test matrix is [tests/unit/fbpro98_stats/README.md](../../tests/unit/fbpro98_stats/README.md).
