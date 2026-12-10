# fbpro98_standings — Test Matrix

Cases covered for the standings library. Convention in [../../../docs/design/testing-unit.md](../../../docs/design/testing-unit.md).

One row per behavior. `[P]` = parametrized. Input: `built` = a league built in code (`leagues.py`), with touchdown records built in code where the row says so; `golden` = a real `.lge` from `tests/unit/fbpro98_lge/data/`, with the season's records from its `.dat` in `tests/unit/fbpro98_stats/data/` (`real_touchdowns`) where the row says so; `lists` = the method tables in `methods.py`; `engine, made-up steps` = `_Ranker` run with steps written in the test, on a league with no games. A "decides" row holds one built league per step: the teams are level on every earlier step, the step decides them, and the next step would have reversed them; each order was worked by hand from `steps.py`, and the comment above each league gives the deciding values and the next step's. Status: ☑ done. **Implemented** — `pytest tests/unit/fbpro98_standings` → 216 passing.

## touchdowns.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Net touchdowns: more scored, more allowed, none scored | built | 10, -10, -5 | `test_net_touchdowns_is_scored_less_allowed` `[P]` | ☑ |
| By team number, 0 for a team without a record | built | (-3, 0, 5) | `test_by_team_in_file_order_with_zero_for_a_missing_team` | ☑ |
| No records | built | all 0 | `test_no_records_is_all_zero` | ☑ |
| Teams 1 and N / 0 and N + 1 | built | accepted / `StandingsError`, the whole message | `test_first_and_last_team_accepted` / `test_team_outside_the_file_rejected` `[P]` | ☑ |
| A team repeated | built | `StandingsError`, the whole message | `test_repeated_team_rejected` | ☑ |

## season.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Teams numbered in file order, with division and conference | built | numbers, divisions, conferences | `test_teams_numbered_in_file_order_with_their_division_and_conference` | ☑ |
| A game counts for both teams | built | both results | `test_a_game_counts_for_both_teams` | ☑ |
| Division and conference games marked | built | flags | `test_games_marked_division_and_conference` | ☑ |
| Won, lost, tied | built | `won` / `lost` | `test_won_and_lost` | ☑ |
| Playoff round reached; champion and runner-up | built | rounds | `test_playoff_round_reached_and_the_final` | ☑ |
| A bye counts by the later round | built | rounds | `test_a_bye_counts_by_the_later_round` | ☑ |
| No champion before the final | built | None | `test_no_champion_before_the_final_is_played` | ☑ |
| Net touchdowns by team number; none given | built | (0, 4, 0, 0); all 0 | `test_net_touchdowns_by_team_number`, `test_net_touchdowns_default_to_zero` | ☑ |
| Real season | golden | 18 teams, 16 games, Miami over Minnesota | `test_real_season` | ☑ |

## steps.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Percentage: tie half a win, no game 0 | built | 3/4, 0 | `test_percentage_counts_a_tie_as_half_a_win_and_no_game_as_zero` | ☑ |
| W-L-T % | built | values | `test_win_percentage_counts_every_game` | ☑ |
| Head-to-head among the level teams only | built | values | `test_head_to_head_counts_only_games_among_the_level_teams` | ☑ |
| Sweep: two teams, beat all, lost to all, cycle, not all played | built | values / None | `test_sweep_*`, `test_no_sweep_*` | ☑ |
| Division and conference % | built | values | `test_division_and_conference_percentage` | ☑ |
| Net points: division, conference, all | built | values | `test_net_points_by_kind_of_game` | ☑ |
| Common games: four accepted, three skipped | built | values / None | `test_common_games_at_the_minimum_apply`, `test_common_games_one_short_of_the_minimum_skipped` | ☑ |
| Net points in common games | built | values | `test_common_net_points` | ☑ |
| Net touchdowns in all games; a team without a record | built | 4, -2, 0 | `test_net_touchdowns_in_all_games` | ☑ |
| Strength of victory, every win | built | 2/9 | `test_strength_of_victory_counts_every_win` | ☑ |
| Strength of schedule, each opponent once or every game | built | 1/6, 2/9 | `test_strength_of_schedule_each_opponent_once_or_every_game` | ☑ |
| Combined ranking, conference and league, shared ranks | built | values | `test_combined_ranking_within_the_conference_or_the_league` | ☑ |
| Division finish: one division, different divisions | built | values / None | `test_division_finish_*` | ☑ |
| Playoff round; champion then runner-up | built | values | `test_playoff_round_and_champion_then_runner_up` | ☑ |

## moves.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Match by name wherever a team moved | built | numbers | `test_teams_match_by_name_wherever_they_moved` | ☑ |
| A renamed team | built | numbers | `test_a_team_move_matches_a_renamed_team` | ☑ |
| Two teams swap names | built | numbers | `test_team_moves_may_swap_names` | ☑ |
| Repeated name, bad move, missing or extra team | built | `StandingsError` | `test_mismatch_rejected` `[P]` | ☑ |

## standings.py and the methods

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Regroup: placed teams and the rest ranked again | engine, made-up steps | A, B, C | `test_regroup_ranks_the_placed_teams_and_the_rest_again` | ☑ |
| Coin toss: a seed repeats it, request order does not matter, answers kept, conference agrees with division | built | equal orders | `test_a_seed_repeats_the_coin_toss`, `test_the_coin_toss_does_not_depend_on_what_was_asked_before`, `test_without_a_seed_the_same_question_gets_the_same_answer`, `test_conference_standings_agree_with_division_standings` `[P]` | ☑ |
| Caller mistakes | built | `ValueError`, the whole message | `test_unknown_method_rejected`, `test_team_moves_need_the_previous_file`, `test_a_division_of_another_file_rejected`, `test_a_conference_of_another_file_rejected` | ☑ |
| A touchdown record for a team not in the file, through `Standings` | built | `StandingsError`, the whole message | `test_a_touchdown_record_for_a_team_not_in_the_file_rejected` | ☑ |
| Empty division; teams that look alike | built | `()`; by position | `test_an_empty_division_has_no_standings`, `test_teams_that_look_alike_stay_apart` | ☑ |
| Every method before week 1 and before the playoffs | golden | each team once | `test_every_method_on_a_season_not_finished` `[P]` | ☑ |
| Game: division and conference lists end with net touchdowns; the league list has none | lists | the steps | `test_game_division_and_conference_lists_end_with_net_touchdowns` `[P]`, `test_game_league_list_has_no_net_touchdowns` | ☑ |
| Game: division standings as the game's screen showed them (2044, 2045, 2046, 2048) or the manual's steps give them (2043), with each season's records (none for 2043); no tie of those seasons gets past conference W-L-T %, so the records only show that they leave the order alone | golden | 2043, 2044, 2045, 2046, 2048 orders | `test_game_division_standings_match_the_game` `[P]` | ☑ |
| Game: conference standings, division winners first, with the season's records | golden | 2047 orders | `test_game_conference_standings_put_division_winners_first` | ☑ |
| Game and scheduler: each division step decides where the next would reverse: W-L-T %, head-to-head, division %, conference %, division net points, net points | built | orders | `test_division_step_decides_where_the_next_would_reverse` `[P]` | ☑ |
| Game: net touchdowns break a tie left by every other step, either way and with both nets negative and one team scoring none; strength of schedule comes first | built | orders | `test_game_net_touchdowns_break_a_tie_left_by_every_other_step` `[P]`, `test_game_strength_of_schedule_comes_before_net_touchdowns` | ☑ |
| Game and NFL: conference puts the division winners first, a worse winner above a better team, then W-L-T % | built | A, C, B, D | `test_conference_puts_division_winners_first_then_by_win_percentage` `[P]` | ☑ |
| Game: each conference tie-breaker decides between division winners where the next would reverse: head-to-head, division %, conference %, division net points, net points; strength of schedule comes before net touchdowns | built | orders | `test_game_conference_step_decides_where_the_next_would_reverse` `[P]`, `test_game_conference_strength_of_schedule_comes_before_net_touchdowns` | ☑ |
| Game: conference, net touchdowns between division winners, either way | built | orders | `test_game_conference_net_touchdowns_break_a_tie_between_division_winners` `[P]` | ☑ |
| Game: regroup after a step places one team | built | T1, T2, T3 | `test_game_ranks_the_placed_teams_and_the_rest_again` | ☑ |
| Game: league, the champion and runner-up first; record ties on strength of schedule, the last step, either way with a seed; the rest by record whatever their playoff round | built | orders | `test_game_league_puts_the_champion_and_runner_up_first`, `test_game_league_breaks_record_ties_on_strength_of_schedule` `[P]`, `test_game_league_ranks_the_rest_by_record_whatever_their_playoff_round` | ☑ |
| Game: conference of one division | built | winner first | `test_game_conference_without_divisions` | ☑ |
| Scheduler: no net touchdowns in its lists; the division list is the game's without it | lists | the steps | `test_scheduler_lists_have_no_net_touchdowns` `[P]`, `test_scheduler_division_list_is_the_games_without_net_touchdowns` | ☑ |
| Scheduler: records never move a level pair, in one division or two | built | the orders without records | `test_scheduler_ignores_net_touchdowns` `[P]` | ☑ |
| Scheduler: division, strength of schedule is the last step before the coin, either way with a seed | built | A, B; B, A | `test_scheduler_strength_of_schedule_is_the_last_step_before_the_coin` `[P]` | ☑ |
| Scheduler: league standings as the 2048 and 2047 standings files | golden | orders | `test_scheduler_league_matches_the_2048_standings_file`, `test_scheduler_league_breaks_a_division_tie_on_division_finish` | ☑ |
| Scheduler and NFL: league sorted by playoff round (a bye by the later round) before the record, and by strength of schedule, every game, before any tie-breaker | built | orders | `test_league_playoff_round_comes_before_the_record` `[P]`, `test_league_strength_of_schedule_sorts_before_the_tie_breakers` `[P]` | ☑ |
| Scheduler: strength of schedule before division finish; division finish skipped across divisions, net points the last step either way with a seed; division finish over point differential | built | orders | `test_scheduler_strength_of_schedule_comes_before_division_finish`, `test_scheduler_division_finish_skipped_across_divisions` `[P]`, `test_scheduler_division_finish_overrides_point_differential` | ☑ |
| Scheduler: conference in league order | golden, built | orders | `test_scheduler_conference_standings_follow_the_league_order`, `test_scheduler_conference_standings_follow_the_league_order_on_a_built_league` | ☑ |
| NFL: every list ends with net points, then net touchdowns | lists | the steps | `test_nfl_lists_end_with_net_points_then_net_touchdowns` `[P]` | ☑ |
| NFL: each division step decides where the next would reverse: W-L-T %, head-to-head, division %, common games, conference %, strength of victory, strength of schedule, combined conference ranking, combined league ranking, common net points | built | orders | `test_nfl_division_step_decides_where_the_next_would_reverse` `[P]` | ☑ |
| NFL: division, net touchdowns break a tie left by every other step, either way; net points come first | built | orders | `test_nfl_division_net_touchdowns_break_a_tie_left_by_every_other_step` `[P]`, `test_nfl_division_net_points_come_before_net_touchdowns` | ☑ |
| NFL: division, the rest restarts at the first tie-breaker, where the game regroups | built | A, C, B, D; A, B, C, D | `test_nfl_restarts_the_rest_at_the_first_tie_breaker_where_the_game_regroups` `[P]` | ☑ |
| NFL: each wild-card step decides between division winners where the next would reverse: head-to-head of two clubs, a sweep of three (beat every other, lost to every other, none in a cycle), conference %, common games at four and skipped at three, strength of victory, strength of schedule, combined conference ranking, combined league ranking, conference net points; net points before net touchdowns | built | orders | `test_nfl_conference_step_decides_where_the_next_would_reverse` `[P]`, `test_nfl_conference_net_points_come_before_net_touchdowns` | ☑ |
| NFL: conference, level teams of one division go by the division steps | built | W1, W2, A, B | `test_nfl_conference_level_teams_of_one_division_go_by_the_division_steps` | ☑ |
| NFL: conference between division winners, league between conference bests, either way | built | orders | `test_nfl_conference_net_touchdowns_break_a_tie_between_division_winners` `[P]`, `test_nfl_league_net_touchdowns_break_a_tie_between_conference_bests` `[P]` | ☑ |
| NFL: each league step decides between teams of both conferences, from the bottom, where the next would reverse: head-to-head, common games, strength of victory, combined league ranking; net points before net touchdowns | built | orders | `test_nfl_league_step_decides_where_the_next_would_reverse` `[P]`, `test_nfl_league_net_points_come_before_net_touchdowns` | ☑ |
| NFL: league, level teams of one conference go by the wild-card steps | built | A, B | `test_nfl_league_level_teams_of_one_conference_go_by_the_conference_steps` | ☑ |
| NFL: league, level teams of one conference, or of one division, are ranked best first where from the bottom would differ | built | C, A, B, D; S, T, X, Y, Z | `test_nfl_league_level_teams_of_one_conference_are_ranked_best_first`, `test_nfl_league_level_teams_of_one_division_are_ranked_best_first` | ☑ |
| NFL: one team advances; each division's best in the conference; each division's, then each conference's, lowest in the league, the league's lowest last | engine, made-up steps | orders | `test_nfl_sends_the_teams_a_step_dropped_back_to_the_first_tie_breaker`, `test_nfl_conference_keeps_only_each_divisions_best`, `test_nfl_league_keeps_each_divisions_then_each_conferences_lowest` | ☑ |
| NFL: league teams of both conferences whose results run in a circle, by the real steps; strength of victory would reverse the lowest | built | G, D, A, B, C, E, F | `test_nfl_league_resolves_teams_of_both_conferences_from_the_bottom` | ☑ |
| NFL: league, from the bottom by the real steps: each division's, then each conference's, lowest; the rest still of both conferences again | built | orders | `test_nfl_league_from_the_bottom_takes_each_divisions_then_each_conferences_lowest`, `test_nfl_league_the_rest_still_of_both_conferences_goes_from_the_bottom_again` | ☑ |
| NFL: league, the rest still of both conferences is resolved from the bottom again; level after every step, the coin's last goes last | engine, made-up steps | orders | `test_nfl_league_resolves_the_rest_from_the_bottom_again`, `test_nfl_league_tosses_the_coin_from_the_bottom_when_every_step_is_level` | ☑ |
| NFL: real season, with its records; the file's ties end at a two-club head-to-head | golden | the league and both conference orders in full | `test_nfl_on_a_real_season` | ☑ |
| Two seasons: 2047 -> 2048 as the 2048 standings file; current teams; a team that changed division; a missing move | golden | orders, error | `test_2047_to_2048_matches_the_2048_standings_file`, `test_answers_are_the_current_files_teams`, `test_a_team_that_changed_division_brings_its_record`, `test_a_missing_team_move_is_an_error` | ☑ |
| Two seasons: the records are the previous file's, either way | built | orders | `test_touchdowns_are_the_previous_seasons` `[P]` | ☑ |
