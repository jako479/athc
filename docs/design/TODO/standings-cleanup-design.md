# Standings cleanup — design

Status: proposal; nothing implemented.

## Why

- `athc standings` calls its rule sets "methods" and names one `scheduler`, after the tool whose order it copied, not after whose rules they are: the league's.
- `--view league` clashes with a rule set named for the league, and the 1-18 list is a ranking, not standings.
- generate-schedule still ranks the previous season with its own code (`scheduler/league_files.py`) and the `.lge` library's own ranker, so the league's ranking lives three times, and generate-schedule's copy has a bug the library's does not: it compares division place across divisions in the 1-18 order.
- The `game` rankings rank every team by the manual's draft-order rule (champion and Super Bowl loser first, then record and strength of schedule) in every week of the season; a draft order is the game's own to produce, and athc should never list one.
- Some functions that build, read, decode or format are named after the noun they return, not what they do.

## Changes

1. **`--method` becomes `--rules`**, the rule set that orders the teams: `league` (default; the league's own ranking, the former `scheduler`, with the game's conference standings in place of the overall order, since the league seeds by them), `game` (the manual's) and `nfl` (the NFL's). The library's `Method` type and the `method=` keyword follow; its `Rules` class, one kind of standings' lists, takes another name. The usage doc, the design docs, the help, the integration goldens, the tests and the matrices follow.
2. **`--view league` becomes `--view rankings`**: the 1-18 list is the one view that is a ranking; `game`, `conference` and `division` are standings and keep their names.
3. **`game` rankings use the game's standings rules**: record, then the manual's page-129 tie-breakers, the same list that seeds the playoffs; the draft-order list (`champion_then_runner_up` and the game's league rules) goes. The comparison doc's Draft order section keeps the game's rule as reference only.
4. **generate-schedule ranks through the library's `league` rules.** `scheduler/league_files.py` and `fbpro98_lge/standings.py` stop ranking; generate-schedule gets the previous season's division finishes and 1-18 order from `fbpro98_standings`, reading last season's `.dat` too for net touchdowns. That fixes the division-place bug (TODO 1.0.0).
5. **Verbs for functions that do work.** A function that builds, reads, decodes or formats something gets a verb; a lookup or a pure value keeps its noun (`net_touchdowns_by_team`, the step functions, `names`):

| Package | Today | New name |
| :--- | :--- | :--- |
| `fbpro98_standings` | `season_of` | `build_season` |
| `athc.standings` | `rows_of` | `build_rows` |
| `athc.standings` | `touchdown_records` | `count_touchdowns` |
| `athc.standings` | `views.percentage`, `record`, `difference` | `format_percentage`, `format_record`, `format_difference` |
| `fbpro98_stats` | `stats_of` | `decode_stats` |
| tests | `real_lge`, `real_touchdowns` | `read_lge_fixture`, `read_touchdown_fixture` |

6. **The comparison doc** loses its scheduler column once generate-schedule uses the library; its PNFL column is the `league` rules.
7. **The usage docs** say which rules show what: `league` the league's own ranking, `game` the game's standings and seeding, `nfl` the NFL's.

## Open questions

- None.
