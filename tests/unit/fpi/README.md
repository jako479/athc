# fpi — Test Matrix

Cases covered for the fpi command's tool package. Convention in [../../../docs/design/testing-unit.md](../../../docs/design/testing-unit.md).

One row per behavior. `[P]` = parametrized. Input: `built` = a league built in code (`../fbpro98_standings/leagues.py`); `golden` = a real `.lge` from `tests/unit/fbpro98_lge/data/`. The page's sorting script is not run by these tests: what it reads (each cell's `data-sort`, each header's `data-first` and `aria-sort`) is tested here, and every header of both tabs was clicked twice in a browser on the 2049 week-15 and 2048 season-end pages. The Elo ratings, the rows and the page frame are the standings tool's ([../standings/README.md](../standings/README.md)); the drawn seeding is the standings library's ([../fbpro98_standings/README.md](../fbpro98_standings/README.md)). Status: ☑ done.

## power.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Elo points to a point; a rating as FPI | values | 25; 1505 is 0, 1530 is 1, 1455 is -2 | `test_constants` | ☑ |
| FPI after one game, a win by 7 between level teams | built | 0.8318 and -0.8318, worked by hand; 0 for a team without a game | `test_fpi_of_one_game` | ☑ |
| OFF and DEF add up to FPI | built | 7.416 and -6.584, and the reverse, worked by hand | `test_offense_and_defense_add_up_to_fpi` | ☑ |
| A team without a game; playoff games never count | built | OFF and DEF 0; the regular season's record, FPI and league average | `test_a_team_without_a_game_has_no_offense_or_defense`, `test_playoff_games_do_not_count` | ☑ |
| Before week 1: level teams keep file order | built | ranks 1 to N, every value 0, no TREND or SOS | `test_rank_ties_keep_file_order` | ☑ |
| TREND: no week, one week, one week and one not played yet, three weeks | built | none; none; none; +2, +1, -3 and 0 | `test_trend_needs_two_weeks_with_games` `[P]` | ☑ |
| TREND is the rank the week before less the rank now | built | both orders, worked by hand | `test_trend_is_the_rank_before_less_the_rank_now` | ☑ |
| SOS: the opponents' average FPI; an opponent once per game; only for a team that has played | built | 1 for the best team's opponent; met twice counts twice; none | `test_sos_ranks_by_opponents_average_fpi`, `test_sos_counts_an_opponent_once_per_game`, `test_sos_only_for_a_team_that_has_played` | ☑ |
| REM SOS: the games left; none left; a team with none left | built | 1 for the best team's opponent; none; none | `test_remaining_sos` | ☑ |
| The rows come in rank order | built | 1 to N, FPI falling | `test_rows_are_in_rank_order` | ☑ |

## projections.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Round names: 1 to 6 rounds with two conferences, 1 to 3 with one; from the file's rounds | values; built | `SB`, `CONF`, `DIV`, `RD <n>`; only `SB` named with one conference | `test_round_names` `[P]`, `test_round_names_follow_the_file` | ☑ |
| The projected record: an even game left, a tie played; two games left with a favorite | built | half a win and half a loss, the tie in neither; the Elo chances added | `test_projected_record_is_exact`, `test_projected_record_adds_each_game_lefts_chance` | ☑ |
| Before week 1 | built | every record even; the shares add up to the places, divisions, finalists and one champion | `test_before_week_one` | ☑ |
| The columns never rise; a division winner is in the playoffs | built, two and four places | PLAYOFF >= each round >= champion | `test_columns_never_rise` `[P]` | ☑ |
| A share counts seasons drawn; 10,000 by default | built | a multiple of 1/200 with 200 drawn; of 1/10,000, near 1/2 in an even final | `test_shares_are_of_the_seasons_drawn`, `test_draws_10000_seasons` | ☑ |
| Clinched and out with a game left that cannot matter | built | 1 and 0 | `test_clinched_and_out` | ☑ |
| Each game is drawn with its Elo chance: a regular-season game left; a playoff game | built | within 0.04 (2,000 drawn) and 0.02 (10,000) of the chance | `test_regular_season_games_are_drawn_with_their_chance`, `test_playoff_games_are_won_by_elo_chance` | ☑ |
| The same seed, the default seed, another seed | built | equal; equal; different | `test_same_seed_same_shares` | ☑ |
| The field after the regular season: not named yet; named by the file; named, both teams of one conference | built | the standings'; the file's, as wild cards; the file's still | `test_the_standings_field_before_the_file_names_one`, `test_named_field_overrides_the_standings`, `test_a_named_field_of_one_conference_is_still_the_field` | ☑ |
| A round the file has in full: played; named, not played; after the final | built | the winners advance; drawn; the champion 1 in every column, the runner-up 0 | `test_played_playoff_games_are_kept`, `test_a_named_game_not_played_is_drawn`, `test_after_the_final` | ☑ |
| A round partly named: a final naming one team; a bye round naming its bye teams | built | paired from the seeds, no error, one champion | `test_round_partly_named_is_paired_from_the_seeds`, `test_bye_round_partly_named_is_paired_from_the_seeds` | ☑ |
| A round in full that the teams left cannot play: a team in two games; a team against itself; a final naming a team that is out | built | paired from the seeds: one of each pair goes on; the two teams left play the final | `test_a_round_the_teams_left_cannot_play_is_paired_from_the_seeds` `[P]`, `test_a_final_naming_a_team_that_is_out_is_paired_from_the_teams_left` | ☑ |
| A round in full whose games cross the conferences; the round after it, not named yet, with three teams of one conference left and one of the other | built | played as the file has it; paired across the league, no error | `test_a_round_across_the_conferences_is_the_files`, `test_a_field_not_split_between_the_conferences_is_paired_across_the_league` | ☑ |
| Real files: the PNFL after rounds 1 and 2 and after the final; the PCFL after the final, its field three teams of one conference and five of the other | golden | each played game's winner still in at the next round in every season, its loser in none; Miami and Texas the champions | `test_real_playoff_games_are_kept` `[P]` | ☑ |
| Byes: six places, two byes | built | seeds 1 and 2 always in round 2; 3 v 6 and 4 v 5 in round 1; 8, 4 and 2 teams in the later rounds | `test_byes_skip_the_first_round` | ☑ |
| No bracket: no playoff games; a round needing more teams than are left; two champions and no final; a round that does not split; one place more than a conference's teams; three conferences | built | the reason, every share None, the records still set | `test_no_bracket` `[P]`, `test_no_bracket_reason` | ☑ |
| As many teams as places | built | a bracket, every team in | `test_as_many_teams_as_places_form_a_bracket` | ☑ |
| One conference: its last round is the final | built | a bracket, one champion | `test_one_conference_bracket` | ☑ |
| Touchdown records: a team the file does not have, with and without a bracket; they break a tie | built | `StandingsError`; the team with more net touchdowns is in | `test_ill_fitting_touchdowns_raise` `[P]`, `test_touchdowns_break_a_tie` | ☑ |

## html.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| One document, two tabs switched by CSS only, FPI first; one inline script, closing the body | built | no link, no `src`; two sections; one `<script>` | `test_two_tabs_css_only` | ☑ |
| Every cell carries the value it sorts by, never its rounded text: W-L-T its W-L-T %, PROJ W-L the wins, a share its number, TREND the change (0 for none); a `--` cell none; the team none (it sorts by name); without a bracket | values; built | `data-sort` to six decimals, or the whole number; no attribute | `test_cells_carry_their_sort_values`, `test_cells_without_a_bracket_carry_their_sort_values` | ☑ |
| Each header says which end a first click puts first, and takes the keyboard; the row naming the groups does not sort | built, both tabs | `asc` on TEAM, RK, SOS, REM SOS, `desc` on the rest; `tabindex="0"` on each | `test_headers_say_which_end_comes_first` `[P]` | ☑ |
| The page opens sorted | built | `aria-sort="descending"` on FPI and on PROJ W-L, on no other header | `test_page_opens_sorted` | ☑ |
| Sortable headers: underlined with a pointer once the script has marked their table, an arrow on the sorted one | built | the rules; the mark added by the script, not in the page | `test_sortable_headers_look_it` | ☑ |
| The script sorts by the cells' values, the team by its text, answers Enter, re-shades the rows; no library, no outside request | built | as listed | `test_the_script_sorts_by_the_cells_values` | ☑ |
| The heading on both tabs, and the title | built | `PNFL Football Power Index 2049` | `test_heading_and_title` | ☑ |
| FPI columns, the row naming their groups, the team column | built | the eight columns; `POWER INDEX` over five, `RANKS` over two; `TEAM` | `test_fpi_columns_and_groups` | ☑ |
| Projections columns follow the rounds: none, `SB`, `CONF` and `SB`, `DIV` too, `RD 2` | built | `MAKE <round>%` between `WIN DIV%` and `WIN SB%`; the glossary lists the same | `test_projection_columns_follow_the_rounds` `[P]`, `test_pnfl_shape_columns` | ☑ |
| No bracket | built | only `W-L-T` and `PROJ W-L`, the reason heading the tab | `test_no_bracket_shows_the_reason` | ☑ |
| Cell formats: records, decimals, a value rounding to zero, TREND up, down, none and unknown, a rank not known, the projected record, shares rounding half up | values | `13-1-0`, `8.7`, `-0.5`, `0.0`, `&uarr;2`, `&darr;1`, `--`, `12.6-4.4`, `37.2`, `37.3`, `100.0`, `0.0` | `test_cell_formats`, `test_trend_colors` | ☑ |
| Orders: FPI by rank, whatever order the rows come in; Projections by wins, level teams by rank; wins level but for a float's last digit | values; built | as listed; still level, by rank | `test_orders`, `test_real_rows_in_their_orders`, `test_level_projected_wins_are_level_whatever_order_they_were_added_in` | ☑ |
| Each tab's number columns one width: on FPI what REM SOS needs, with 9 pixels a side; on Projections what MAKE CONF% needs | built | `width: 46px` and `padding` 9 px on FPI, `width: 74px` on Projections, on every cell but the team's | `test_number_columns_one_width` | ☑ |
| W-L-T one width on both tabs, 81 pixels, after each tab's own rule | built | `width: 63px` and 9 px a side on each row's second cell | `test_w_l_t_one_width_on_both_tabs` | ☑ |
| Each tab's table as wide as its columns, no width of its own; every team cell cut to the frame's width, its whole name on hover | built | no `.tab-fpi table` or `.tab-projections table` rule; `title="A"` and the `cut` box | `test_tables_as_wide_as_their_columns` | ☑ |
| No group buttons, marks, seeds or gaps; every second row shaded | built | as listed | `test_no_group_buttons_no_marks` | ☑ |
| The note under each table, then the glossary of the tab's columns, in ESPN's wording with the league named | built | the spec's note; each column's meaning | `test_note_and_glossaries`, `test_projection_meanings` | ☑ |
| Each column's header shows its glossary line as a tooltip, escaped; none on the team's header | built | 8 on FPI, 6 on Projections, each a glossary line word for word | `test_headers_carry_their_glossary_text` | ☑ |
| Names escaped on both tabs, in the title and the heading | built | `A&amp;M &lt;B&gt;` | `test_names_are_escaped` | ☑ |
