# fbpro98_standings — Test Matrix

Cases covered for the standings library. Convention in [../../../docs/design/testing-unit.md](../../../docs/design/testing-unit.md).

One row per behavior. `[P]` = parametrized. Input: `built` = a league built in code (`leagues.py`), its games played or not, with touchdown records built in code where the row says so; `golden` = a real `.lge` from `tests/unit/fbpro98_lge/data/`, with the season's records from its `.dat` in `tests/unit/fbpro98_stats/data/` (`real_touchdowns`) where the row says so; `lists` = the tables in `rules.py`; `engine, made-up steps` = `_Ranker` run with steps written in the test. A "decides" row holds one built league per step: the teams are level on every earlier step, the step decides them, and the next step would have reversed them; each order was worked by hand from `steps.py`, and the comment above each league gives the deciding values. Status: ☑ done. **Implemented** — `pytest tests/unit/fbpro98_standings` → 147 passing.

## touchdowns.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Net touchdowns: more scored, more allowed, none scored | built | 10, -10, -5 | `test_net_touchdowns_is_scored_less_allowed` `[P]` | ☑ |
| By team number, 0 for a team without a record | built | (-3, 0, 5) | `test_by_team_in_file_order_with_zero_for_a_missing_team` | ☑ |
| No records | built | all 0 | `test_no_records_is_all_zero` | ☑ |
| Teams 1 and N / 0 and N + 1 | built | accepted / `StandingsError`, the whole message | `test_first_and_last_team_accepted` / `test_team_outside_the_file_rejected` `[P]` | ☑ |
| A team repeated | built | `StandingsError`, the whole message | `test_repeated_team_rejected` | ☑ |
| Records from the stats file: both blocks, one block only, number order, no teams | built stats | records | `test_records_from_both_blocks`, `test_a_team_in_one_block_only_counts_zero_in_the_other` `[P]`, `test_records_in_team_number_order`, `test_no_teams_no_records` | ☑ |
| Records from a real `.dat`: before week 1, after week 16 | golden | none; team 8 47 scored, 28 allowed | `test_before_week_one_has_no_records`, `test_real_season` | ☑ |

## season.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Teams numbered in file order, with division and conference | built | numbers, divisions, conferences | `test_teams_numbered_in_file_order_with_their_division_and_conference` | ☑ |
| A game counts for both teams; division and conference games marked; won, lost, tied | built | results, flags | `test_a_game_counts_for_both_teams`, `test_games_marked_division_and_conference`, `test_won_and_lost` | ☑ |
| Playoff round reached and playoffs over; a bye counts by the later round | built | rounds, flags | `test_playoff_round_reached_and_the_final`, `test_a_bye_counts_by_the_later_round` | ☑ |
| A game not played yet counts as reaching its round, not as won; a half-played round is not played | built | rounds, flags | `test_a_scheduled_game_counts_as_reaching_its_round`, `test_a_half_played_round_is_not_played` | ☑ |
| The field: not named before round 1 is set; four of five / five of five with byes; no playoffs | built | not named; not named / named; named | `test_no_playoff_team_before_the_game_sets_round_one`, `test_the_field_is_named_once_every_bye_team_is` `[P]`, `test_a_league_without_playoffs_names_its_whole_field` | ☑ |
| Regular season over: 0 / 1 game left | built | over / not | `test_regular_season_over_when_no_game_is_left` `[P]` | ☑ |
| Net touchdowns by team number; none given | built | (0, 4, 0, 0); all 0 | `test_net_touchdowns_by_team_number`, `test_net_touchdowns_default_to_zero` | ☑ |
| Real season after the final; after week 16 | golden | 18 teams, 16 games, Miami 4, Minnesota 3; the eight teams round 1 names | `test_real_season`, `test_real_season_between_the_regular_season_and_round_one` | ☑ |

## steps.py and rules.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Percentage: tie half a win, no game 0 | built | 3/4, 0 | `test_percentage_counts_a_tie_as_half_a_win_and_no_game_as_zero` | ☑ |
| W-L-T %; head-to-head among the level teams only; division and conference % | built | values | `test_win_percentage_counts_every_game`, `test_head_to_head_counts_only_games_among_the_level_teams`, `test_division_and_conference_percentage` | ☑ |
| Net points: division, all | built | values | `test_net_points_by_kind_of_game` | ☑ |
| Strength of schedule, each opponent once or every game | built | 1/6, 2/9 | `test_strength_of_schedule_each_opponent_once_or_every_game` | ☑ |
| Net touchdowns; a team without a record | built | 4, -2, 0 | `test_net_touchdowns_in_all_games` | ☑ |
| Division finish: one division, different divisions | built | values / None | `test_division_finish_*` | ☑ |
| Playoff round | built | values | `test_playoff_round` | ☑ |
| The division list is the manual's; its strength of schedule counts each opponent once | lists | the steps; 1/6 | `test_division_list_is_the_manuals`, `test_division_strength_of_schedule_counts_each_opponent_once` | ☑ |
| The rankings list; its strength of schedule counts every game | lists | the steps; 2/9 | `test_rankings_list`, `test_rankings_strength_of_schedule_counts_every_game` | ☑ |

## moves.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Match by name wherever a team moved | built | numbers | `test_teams_match_by_name_wherever_they_moved` | ☑ |
| A renamed team | built | numbers | `test_a_team_move_matches_a_renamed_team` | ☑ |
| Two teams swap names | built | numbers | `test_team_moves_may_swap_names` | ☑ |
| Repeated name, bad move, missing or extra team | built | `StandingsError` | `test_mismatch_rejected` `[P]` | ☑ |

## standings.py: the engine

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Regroup: placed teams and the rest ranked again | engine, made-up steps | A, B, C | `test_regroup_ranks_the_placed_teams_and_the_rest_again` | ☑ |
| Coin toss: a seed repeats it, request order does not matter, answers kept, conference agrees with division | built | equal orders | `test_a_seed_repeats_the_coin_toss`, `test_the_coin_toss_does_not_depend_on_what_was_asked_before`, `test_without_a_seed_the_same_question_gets_the_same_answer`, `test_conference_standings_agree_with_division_standings` `[P]` | ☑ |
| Caller mistakes | built | `ValueError`, the whole message | `test_team_moves_need_the_previous_file`, `test_a_division_of_another_file_rejected`, `test_a_conference_of_another_file_rejected` | ☑ |
| A touchdown record for a team not in the file, through `Standings` | built | `StandingsError`, the whole message | `test_a_touchdown_record_for_a_team_not_in_the_file_rejected` | ☑ |
| Empty division; teams that look alike | built | `()`; by position | `test_an_empty_division_has_no_standings`, `test_teams_that_look_alike_stay_apart` | ☑ |
| Every answer before week 1, after week 16, after rounds 1 and 2 | golden | each team once; one known place per team | `test_every_answer_on_a_season_not_finished` `[P]` | ☑ |

## Division and conference standings

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Division standings as the game's screen showed them (2044, 2045, 2046, 2048) or the manual's steps give them (2043), with each season's records (none for 2043); no tie of those seasons gets past conference W-L-T %, so the records only show that they leave the order alone | golden | 2043, 2044, 2045, 2046, 2048 orders | `test_division_standings_match_the_game` `[P]` | ☑ |
| Conference standings, division winners first, with the season's records | golden | 2047 orders | `test_conference_standings_put_division_winners_first` | ☑ |
| Each division step decides where the next would reverse: W-L-T %, head-to-head, division %, conference %, division net points, net points | built | orders | `test_division_step_decides_where_the_next_would_reverse` `[P]` | ☑ |
| Net touchdowns break a tie left by every other step, either way and with both nets negative and one team scoring none; strength of schedule comes first | built | orders | `test_net_touchdowns_break_a_tie_left_by_every_other_step` `[P]`, `test_strength_of_schedule_comes_before_net_touchdowns` | ☑ |
| Conference puts the division winners first, a worse winner above a better team, then W-L-T % | built | A, C, B, D | `test_conference_puts_division_winners_first_then_by_win_percentage` | ☑ |
| Each conference tie-breaker decides between division winners where the next would reverse; strength of schedule before net touchdowns; net touchdowns either way | built | orders | `test_conference_step_decides_where_the_next_would_reverse` `[P]`, `test_conference_strength_of_schedule_comes_before_net_touchdowns`, `test_conference_net_touchdowns_break_a_tie_between_division_winners` `[P]` | ☑ |
| Regroup after a step places one team | built | T1, T2, T3 | `test_ranks_the_placed_teams_and_the_rest_again` | ☑ |
| Conference of one division | built | winner first | `test_conference_without_divisions` | ☑ |

## Rankings

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| 2047 and 2046 as the league's 2048 and 2047 standings files, with each season's records | golden | orders | `test_rankings_match_the_2048_standings_file`, `test_rankings_break_a_division_tie_on_division_finish` | ☑ |
| The PCFL's final, rankings and divisions worked by hand | golden | orders | `test_pcfl_rankings_and_divisions` | ☑ |
| Playoff round (a bye by the later round) before the record | built | A, E, C, B, D, F | `test_playoff_round_comes_before_the_record` | ☑ |
| A team in a game not played yet ranks above the teams out of the playoffs; a final not played decides nothing / played decides | built | orders | `test_a_team_in_a_scheduled_playoff_game_ranks_above_the_rest`, `test_a_final_not_played_decides_nothing` `[P]` | ☑ |
| Strength of schedule (every game) before any tie-breaker and before division finish | built | orders | `test_strength_of_schedule_sorts_before_the_tie_breakers`, `test_strength_of_schedule_comes_before_division_finish` | ☑ |
| Division finish follows the division standings' net touchdowns, either way; net touchdowns never order teams of different divisions | built | orders | `test_division_finish_follows_the_division_standings_net_touchdowns` `[P]`, `test_net_touchdowns_never_order_teams_of_different_divisions` | ☑ |
| Division finish skipped across divisions, net points either way with a seed; division finish over net points | built | orders | `test_division_finish_skipped_across_divisions` `[P]`, `test_division_finish_overrides_net_points` | ☑ |

## Known rankings

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| 2047 before week 1, after week 16, after rounds 1 and 2, after the final | golden | the last 0, 10, 14, 16, 18 places known, in the rankings' order | `test_2047_known_rankings_as_the_season_went` `[P]` | ☑ |
| The PCFL's final | golden | every place | `test_pcfl_known_rankings` | ☑ |
| With the previous season: the current file's teams | golden | Los Angeles for Baltimore | `test_known_rankings_answer_with_the_current_files_teams` | ☑ |
| 0 / 1 regular-season game left | built | the places out of the playoffs / none | `test_every_place_blank_while_a_regular_season_game_is_left` `[P]` | ☑ |
| Round 1 half played; final set; final played | built | 2, 4, 6 places | `test_a_playoff_team_once_every_game_of_its_last_round_is_played` `[P]` | ☑ |
| A bye team not set / every bye team set, before and after round 1 | built | none / the team out of the playoffs; none / it and round 1's loser | `test_no_place_known_until_every_bye_team_is_set` `[P]` | ☑ |

## Two seasons

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| 2047 -> 2048 as the 2048 standings file, with 2047's records; current teams; a team that changed division (2046 -> 2047, with 2046's records); a missing move | golden | orders, error | `test_2047_to_2048_matches_the_2048_standings_file`, `test_answers_are_the_current_files_teams`, `test_a_team_that_changed_division_brings_its_record`, `test_a_missing_team_move_is_an_error` | ☑ |
| The records are the previous file's, either way | built | orders | `test_touchdowns_are_the_previous_seasons` `[P]` | ☑ |
