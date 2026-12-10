# standings — Test Matrix

Cases covered for the standings command's tool package. Convention in [../../../docs/design/testing-unit.md](../../../docs/design/testing-unit.md).

One row per behavior. `[P]` = parametrized. Input: `built` = a league or a `StatsFile` built in code; `golden` = a real `.lge` from `tests/unit/fbpro98_lge/data/` or a real `.dat` from `tests/unit/fbpro98_stats/data/`. Status: ☑ done.

## records.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Overall wins, losses, ties | built | 1-1-1 | `test_overall_counts_wins_losses_and_ties` | ☑ |
| Home and away | built | home 1-0, away 0-1 | `test_home_and_away` | ☑ |
| Division and conference | built | division 1-0, conference 1-1 | `test_division_and_conference` | ☑ |
| Points for and against | built | 27, 47 | `test_points_for_and_against` | ☑ |
| Streak: wins, losses, tie last, tie ends the run, no games | built | `W2`, `L2`, `-`, `W1`, `-` | `test_streak` `[P]` | ☑ |
| Playoff games not counted | built | regular season only | `test_playoff_games_not_counted` | ☑ |
| Every team has a row | built | one per team | `test_every_team_has_a_row` | ☑ |
| Rows match the file's records | golden | W, L, T, PF, PA tallied by hand from each file's scores | `test_rows_match_the_file_records` `[P]` | ☑ |

## touchdowns.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Scored from the team's season block, allowed from its opponents' | built | `(1, 3, 1)`, `(2, 2, 0)` | `test_records_from_both_blocks` | ☑ |
| A team in one block only counts 0 in the other | built | `(3, 0, 2)`, `(4, 3, 0)` | `test_a_team_in_one_block_only_counts_zero_in_the_other` `[P]` | ☑ |
| Records in team number order | built | ids `2, 5` | `test_records_in_team_number_order` | ☑ |
| No teams in either block | built | `()` | `test_no_teams_no_records` | ☑ |
| Before week 1, the season blocks cleared | golden (`PNFL-before-week1.dat`) | `()` | `test_before_week_one_has_no_records` | ☑ |
| A real season: team 8's categories summed by hand | golden (`PNFL-after-week16.dat`) | `(8, 47, 28)` | `test_real_season` | ☑ |

## views.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Game view: conference columns, divisions stacked, the shorter block padded | built | exact lines | `test_game_view` | ☑ |
| Game view: a conference with fewer divisions, the other's last block alone | built | exact lines | `test_game_view_conference_with_fewer_divisions` | ☑ |
| League view: title, header, every team numbered | built | exact lines | `test_league_view` | ☑ |
| Conference view: each conference numbered from 1 | built | exact lines | `test_conference_view` | ☑ |
| Division view: conference titles, division headers | built | exact lines | `test_division_view` | ☑ |
| One named conference: one column, its own name | built | exact lines | `test_game_view_one_conference` | ☑ |
| PCT: no games, no wins, half, a tie, above a half, below a half, a half rounds up (two), all wins | values | `.000` `.000` `.500` `.500` `.667` `.333` `.813` `.563` `1.000` | `test_percentage` `[P]` | ☑ |
| Record: no ties, ties, no games | values | `2-1` `0-1-1` `0-0` | `test_record` `[P]` | ☑ |
| DIFF: ahead, behind, even | values | `+23` `-8` `0` | `test_difference` `[P]` | ☑ |
