# standings — Test Matrix

Cases covered for the standings command's tool package. Convention in [../../../docs/design/testing-unit.md](../../../docs/design/testing-unit.md).

One row per behavior. `[P]` = parametrized. Input: `built` = a league built in code; `golden` = a real `.lge` from `tests/unit/fbpro98_lge/data/`. The touchdown records are the standings library's ([../fbpro98_standings/README.md](../fbpro98_standings/README.md)). Status: ☑ done.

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
| Surfaces: stadium 0, 1, 2, the home team's | built | grass/turf, indoors/outdoors for both teams | `test_surface_splits` `[P]` | ☑ |
| A tie on turf outdoors | built | `0-0-1` in its splits | `test_tie_counts_in_its_surface` | ☑ |
| Overtime: a win, a regulation loss, a tie | built | `1-0-1`, `0-1` | `test_overtime_split` | ☑ |
| SOS: an opponent met twice counts twice; a tie counts a quarter of a win | built | 4/9; 1/4 | `test_sos_counts_each_game`, `test_sos_with_ties` | ☑ |
| SOV: the games won only | built | 2/6; 0 with no win | `test_sov_counts_wins_only`, `test_sos_with_ties` | ☑ |
| No games: SOS and SOV 0, splits 0-0 | built | 0 | `test_no_games_zero` | ☑ |
| Record against each division, file order across conferences | built | A: 1-0, 0-1, 0-0-1 | `test_vs_divisions_in_file_order` | ☑ |
| 2049 after week 15: each team's division records add up to its record; its own is its DIV | golden | every team | `test_real_vs_divisions_add_up_to_the_record` | ☑ |
| 2049 after week 15: Denver's and Atlanta's surfaces, overtime, SOS, SOV | golden | worked by hand from the bytes | `test_real_2049_week_15_rows` | ☑ |

## elo.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Constants; every team 1505 before week 1 | values; golden | 1505, 20; 18 × 1505 | `test_constants`, `test_everyone_starts_at_1505` | ☑ |
| Equal teams; 100 points up / down | values | 0.5; 0.6401 / 0.3599 | `test_equal_teams_even`, `test_hundred_points_is_about_64_percent` | ☑ |
| A win, an upset, a tie, a tie between equals | built | worked by hand from the formula | `test_update_after_a_win`, `test_update_after_an_upset`, `test_update_after_a_tie`, `test_tie_between_equal_teams_changes_nothing` | ☑ |
| Week order, then file order; playoff games never count | built | the tests' own copy of the formula, in order | `test_ratings_follow_week_then_file_order`, `test_playoff_games_do_not_count` | ☑ |
| Up to a week: none, one of two, every week, one more than the file has | built | every team 1505; as with week 2 unplayed; as with every week | `test_ratings_after_no_week_are_the_start`, `test_ratings_after_one_week`, `test_ratings_after_every_week_is_the_default` | ☑ |

## views.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Standings table: divisions in file order, a blank line between, columns aligned across them | built | exact lines | `test_divisions_in_file_order_with_blank_lines` | ☑ |
| No conference lines; a named conference keeps its name | built | division headers only; `BIG NORTH` | `test_no_conference_lines`, `test_named_conference_keeps_its_name` | ☑ |
| `PLAYOFF %` column; none without a bracket | built | `100%`, `0%`, a chance between; no column | `test_playoff_percent_column`, `test_no_column_without_a_bracket` | ☑ |
| A team that clinched its division on top | built picture | Buffalo above Miami | `test_clinched_winner_on_top` | ☑ |
| A mark leads the name with a dash: `*`, `z`, `y`, `x`, `e`; none without | built picture | `z-Miami Dolphins`; `Miami Dolphins` | `test_mark_leads_the_name` `[P]` | ☑ |
| PCT: no games, no wins, half, a tie, above a half, below a half, a half rounds up (two), all wins | values | `.000` `.000` `.500` `.250` `.667` `.333` `.813` `.563` `1.000` | `test_percentage` `[P]` | ☑ |
| Record: no ties, ties, no games | values | `2-1` `0-1-1` `0-0` | `test_record` `[P]` | ☑ |
| DIFF: ahead, behind, even | values | `+23` `-8` `0` | `test_difference` `[P]` | ☑ |

## race.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Exact at 12 relevant games, estimate at 13 | built | 4,096 results each; no results | `test_exact_at_twelve_relevant_games`, `test_estimate_at_thirteen` | ☑ |
| Relevant games: each team has a game left / one has none | built | the conference's own games; every game | `test_other_conference_games_are_not_relevant_when_every_team_has_a_game_left`, `test_every_game_is_relevant_when_a_team_has_none_left` | ☑ |
| An exact chance worked by hand, each result weighed by its games' Elo chances | built | the weighted sum; A + B = 1 | `test_exact_chance_by_hand` | ☑ |
| Exact chance weighs the results; a clinched chance stays exactly 1 | built | A's Elo chance to win the one game; 1 and 0 | `test_exact_chance_weights_results`, `test_clinched_chance_stays_exactly_one` | ☑ |
| The estimate: repeatable, 10,000 seasons, marks from the bounds only | built | equal pictures; a multiple of 1/10,000 near 1/2; `z`, `e`, no bye | `test_estimate_is_repeatable`, `test_estimate_uses_10000_seasons`, `test_estimate_marks_come_from_the_bounds` | ☑ |
| The estimate draws each game with its chance | built | within 0.02 of the binomial sum | `test_estimate_draws_with_the_chances` | ☑ |
| The bounds never claim more than the exact answer | 200 seeded random built leagues, 1-8 games left | every claim holds in every result; over 100 claims | `test_bounds_never_claim_more_than_the_exact_answer` | ☑ |
| Mark precedence: `*`, `z`, `y`, `x` (a bye without the division too), `e`, none | values | the first that applies | `test_marks_precedence` `[P]` | ☑ |
| The race gives `*` to the two bye teams, `z` and `y`; `x` while the division is open | built | A and C `*`, E `z`, B, D, F `y`; A and B `x` | `test_bye_teams_marked_star`, `test_berth_clinched_with_the_division_open_marked_x` | ☑ |
| `PLAYOFF %`: proven 1 and 0; 1 and 199/200 not proven; 0.9945; 1/200; 0.00499; 0 not proven; 37/100 | values | `100%` `0%` `>99%` `>99%` `99%` `1%` `<1%` `<1%` `37%` | `test_chance_text` `[P]` | ☑ |
| After the regular season: the file's named field; the file over the standings; the field not named yet | golden; built | 100/0, berths as named; A and C out, B and D in as wild cards; the standings decide | `test_regular_season_over_uses_the_files_field`, `test_files_field_overrides_the_standings`, `test_regular_season_over_before_the_field_is_named` | ☑ |
| No bracket | built | the `NoBracket` passed on | `test_no_bracket_is_passed_on` | ☑ |
| Mid-playoffs: after rounds 1 and 2 | golden | 100/0, berths as round 1 names, no results | `test_mid_playoffs_uses_the_files_field` `[P]` | ☑ |

## scenarios.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Minimal forms cover exactly; known DNF and CNF; games that do not matter left out | values (300 seeded random truth tables, 0-6 games) | expansion equals the table | `test_minimal_forms_cover_exactly`, `test_minimal_dnf_known`, `test_minimal_cnf_known`, `test_minimal_forms_skip_games_that_do_not_matter` | ☑ |
| A search stops past its limit: 16 terms with a limit of 15 / 16 | values | None / 16 terms | `test_a_cover_past_its_limit_stops` | ☑ |
| The user's example over the 12 AFC games left after week 14 of 2049 | golden truth table | the five musts, in the design's words | `test_all_of_this_form` | ☑ |
| Form: any-one when shorter, own games first in a line; a tie to all-of-this; one line inline; true in every result | built | as listed | `test_any_one_form_when_shorter`, `test_own_games_first_in_each_line`, `test_tie_goes_to_all_of_this`, `test_one_line_reads_inline`, `test_whatever_happens` | ☑ |
| Choices: does not win both / all 3, does not lose both / all 3; the team's own; one team's choices in file order | built | as listed | `test_does_not_win_both` `[P]`, `test_own_choice_reads_from_the_team`, `test_choices_by_subject_in_file_order` | ☑ |
| Weeks: shown with more than one week left, for the team's own single games too, inline | built | `Week 1: ...`; none; `... in week 2` | `test_week_shown_only_with_more_than_one_week_left`, `test_own_single_game_gets_its_week`, `test_week_shown_inline` | ☑ |
| Lines: 8 listed; 16 both ways; 9 one way, 8 the other | built | listed; "too many to list"; the 8 | `test_eight_lines_listed`, `test_too_many_lines`, `test_shorter_form_too_long_falls_back_to_the_other` | ☑ |
| "N% of the ways" stays a count with uneven Elo chances | built | 50% | `test_ways_share_stays_a_count` | ☑ |
| Only with two weeks left: three weeks left / two; a season of two weeks | built | none / some; some | `test_scenarios_only_with_two_weeks_left`, `test_scenarios_with_fewer_than_three_weeks` | ☑ |
| Two teams share a name | built | official names | `test_shared_team_name_uses_the_official_name` | ☑ |
| Scenarios: the open line, standings order, heading; the bye goal; settled teams left out; none in an estimate or after the regular season | built | as listed | `test_open_line_for_points_or_coin`, `test_bye_goal_with_byes`, `test_settled_teams_have_no_scenario`, `test_no_scenarios_in_an_estimate`, `test_no_scenarios_after_the_regular_season` | ☑ |

## frame.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| The style rules name each tab; a table width per tab, the most it takes, none for a tab without a table | values | each tab's selectors; `width: 100%; max-width: 300px`; no rule | `test_style_names_each_tab` | ☑ |
| The League, Conference and Division rules only with groups | values | none without; all with | `test_style_without_groups_has_no_button_rules` | ☑ |
| A page's own rules, just before the glossary's; none by default | values | in order | `test_extra_rules_come_before_the_glossary` | ☑ |
| A page's own table rules, right after the widths; none by default | values | in order | `test_table_rules_come_right_after_the_widths` | ☑ |
| A glossary entry never splits across the glossary's columns | values | `break-inside: avoid` on each entry | `test_a_glossary_entry_never_splits_across_columns` | ☑ |
| A column's header carries a tooltip, escaped; none for the team's header or without titles | values | `title="..."` on the named headers only | `test_table_titles_give_headers_tooltips` | ☑ |
| The attributes that make a column sort: which end first, the keyboard, the column the table opens sorted by | values | `desc`, `asc` for a lowest-first column, `aria-sort` on the opened one | `test_sort_attributes_say_which_end_comes_first` | ☑ |
| The sorting rules and script: only a sortable header looks it, once the script has marked its table; every section of a table sorts together; no library, no outside request | values | as listed | `test_sort_rules_and_script` | ☑ |
| A table's group names: a row above each section's header row, a cell spanning each group, escaped; none without names | values | the row; one per section; the same table without it | `test_table_group_names_row`, `test_table_group_names_row_heads_every_section` | ☑ |
| The tab bar: the switches, the first on, each heading escaped, the tab names | values | exact lines | `test_tab_bar_first_tab_on` | ☑ |
| A row: the team cell, then one cell per column, a line before each group | values | exact cells | `test_team_row_is_the_team_cell_then_each_columns` | ☑ |
| The team cell: the name in a 147-pixel box that ends a long one in an ellipsis; the whole name, escaped, on hover | values | `title`, `<div class="cut">`, the `.cut` rule | `test_team_row_cuts_a_long_name_and_shows_it_whole_on_hover` | ☑ |
| More attributes on a page's request: a header cell's by column name, the team column's by its head; a row's cells'; none by default | values | exact cells; the same table and row without them | `test_table_header_attributes`, `test_team_row_cell_attributes` | ☑ |
| A glossary line, escaped; the glossary around its items; the document from doctype to `</html>`, the title escaped | values | exact lines | `test_glossary_item_escapes_its_text`, `test_glossary_wraps_its_items`, `test_document_from_doctype_to_html` | ☑ |

## html.py

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| One document, ESPN's four tabs then Playoff Picture, switched by CSS only, Standings first; one inline script, closing the body | built | no link, no `src`; five sections; one `<script>` | `test_tabs_css_only` | ☑ |
| ESPN's sortable columns, on every section's header: W to PCT and PF to STRK on Standings, and PLAYOFF %, W to PCT on Expanded and Vs. Division, none on Playoff, never the team; which end a first click puts first | built `[P]` | `desc`, but `asc` on L and PA; `tabindex="0"` | `test_espns_sortable_columns` | ☑ |
| The tables open marked as sorted by PCT; Playoff has no mark and no sort value | built | `aria-sort="descending"` on PCT alone | `test_page_opens_sorted_by_pct` | ☑ |
| Each cell of a sortable column carries the value it sorts by | built | the number; PCT to six decimals; DIFF signed; STRK the run, a losing run below zero, no run 0; four values a row on Expanded and Vs. Division | `test_cells_carry_their_sort_values` | ☑ |
| PLAYOFF % sorts by the chance; its glossary line is ESPN's, the league named; no column without a bracket | built | 1 for a team that is in, 0 for one that is out, the chance to six decimals; `Chance to make the PNFL playoffs, according to FPI.` | `test_playoff_chance_sorts_by_the_chance` | ☑ |
| The sorting is the frame's: its rule and its script | built | the underline rule; no library, no outside request | `test_sorting_is_the_shared_script` | ☑ |
| No Playoff Picture tab with three weeks left or without a bracket | built | ESPN's four tabs only | `test_playoff_picture_tab_only_with_two_weeks_left` | ☑ |
| Headings with the season; the title is the first | built | `PNFL Standings 2049`, `PNFL Playoff Standings 2049`, `PNFL Expanded Standings 2049` | `test_headings_with_season` `[P]` | ☑ |
| League, Conference, Division buttons on every tab but Playoff, Division first | built | as listed | `test_group_buttons_on_every_tab_but_playoff` | ☑ |
| Vs. Division: W-L-T-PCT, then each division, AFC first, a line before each conference, `--` with no game; shared initials name the whole division | built | `AFC E`..`NFC W`, `2-0`, `0-0-1`, `--`; `C1 D1`.. | `test_vs_division_columns`, `test_vs_division_shared_initials_use_the_whole_name` | ☑ |
| Division, Conference and League tables in the spec's order; one conference, one table | built | as listed | `test_division_conference_league_tables`, `test_one_conference_one_table` | ☑ |
| One table per group in an 880-pixel frame; a gap between sections; every second row shaded | built | 1 table, 3 gaps, 4 shaded rows | `test_one_table_per_group` | ☑ |
| A mark leaves its row as tall as the rest | built | the superscript's line height 0 | `test_marks_do_not_stretch_rows` | ☑ |
| Each column's header shows its glossary line as a tooltip | built | `Wins` on W, PLAYOFF %'s line, `Conference Tie Break Used`, `Record in Overtime Games` | `test_headers_carry_their_glossary_text` | ☑ |
| Each tab's number columns one width, Playoff's too; W, L and T narrower; REASON left out | built | `width: 30px` on the four tabs, W, L and T `width: 14px` after it; no 7 px padding | `test_number_columns_one_width` | ☑ |
| Each tab's tables as wide as their columns, the team column the frame's 165 pixels, Rankings' too; every team cell's whole name on hover | built | no table rule for any tab; `title="A"` | `test_tables_as_wide_as_their_columns_team_column_one_width` | ☑ |
| Rankings' team cells as every tab's: a decided place's name in the frame's box, whole on hover; an open place its number only, no hover | built | the `cut` box on all 8; no `title` before any place is decided | `test_rankings_team_cells_like_every_tab`, `test_rankings_names_escaped` | ☑ |
| Standings columns and `PLAYOFF %`; none without a bracket | built | ESPN's 12 and `PLAYOFF %` | `test_standings_columns`, `test_standings_columns_without_a_bracket` | ☑ |
| Playoff columns, seeds 1 to N in conference order; SOS and SOV | built | as listed | `test_playoff_columns_and_seed_numbers`, `test_playoff_sos_and_sov` | ☑ |
| REASON: none, one team, two and three teams, the coin, before week 1, shared names | built | the sentences; `--` | `test_reason_text` `[P]`, `test_reason_over_two_and_three_teams`, `test_coin_toss_reason`, `test_no_reason_before_week_one`, `test_reason_names_two_teams_sharing_a_name` | ☑ |
| Expanded columns: indoors on turf, a tie, overtime; no overtime game | built | `0-0`, `1-0-1`, `1-0-1`, `0-0`, `1-0`; `--` | `test_expanded_columns` | ☑ |
| Marks before the names on every tab; each of `*`, `z`, `y`, `x`, `e` | built | `<sup>z</sup>A`, `<sup>e</sup>B`; `<sup>*</sup>A` and so on | `test_marks_before_names_on_every_tab`, `test_every_mark_before_the_name_on_every_tab` `[P]` | ☑ |
| Glossary per tab; the marks the bracket can give (`*` with byes, `y` and `x` with wild cards, none without a bracket) | built | as listed | `test_glossary_per_tab`, `test_glossary_marks_the_bracket_can_give` | ☑ |
| Playoff Picture tab: Clinched and Eliminated on one line each, then scenarios, no glossary; the Playoff tab's glossary under its table; after the regular season; none yet | built | as listed | `test_playoff_picture_tab_with_two_weeks_left`, `test_picture_after_the_regular_season`, `test_nothing_clinched_yet` | ☑ |
| No bracket: the reason, the tables, no picture | built | the sentence | `test_no_bracket_shows_the_reason` | ☑ |
| Rankings tab, last, once the regular season is over: every place numbered, a decided place with its team, an open one its number only; its heading | built, the season over, round 1 named | places 1-4 open, 5-8 the four teams out; `PNFL Rankings 2049` | `test_rankings_tab_last_once_the_regular_season_is_over` | ☑ |
| Rankings tab: one table under the league's name, every second row shaded, no glossary, no buttons | built, the season over | 1 table, head `PNFL`, 4 shaded rows | `test_rankings_tab_layout` | ☑ |
| No Rankings tab with a regular-season game left; the tab with nothing decided yet; without playoffs, every place decided and no Playoff Picture | built: B v D left; the season over, round 1 not named; no playoffs, B v D played | ESPN's four tabs; places 1-8 open; the four and Rankings, D last | `test_no_rankings_tab_while_a_regular_season_game_is_left`, `test_rankings_tab_before_any_place_is_decided`, `test_rankings_tab_without_playoffs_every_place_decided` | ☑ |
| Rankings names escaped | built | `P&amp;L`, `A&amp;B &lt;C&gt;` | `test_rankings_names_escaped` | ☑ |
| Names escaped | built | `A&amp;B &lt;C&gt;` | `test_names_escaped` | ☑ |
