# scorebug — Test Matrix

Cases covered for the scorebug, `src/athc/scorebug`. Convention in [../../../docs/design/testing-unit.md](../../../docs/design/testing-unit.md).

The tests came with the scorebug, with only their imports, paths and the names of what athc replaced changed. So the files that came are listed one row each, by what they cover; those that are new here, the messages, the template matching, what wakes the app and the teams' records from the league file and from the stadium screen, a penalty, the results of a play, the new down and a new score, have a row per case. `[P]` = parametrized over variants. Status: ☐ planned · ☑ done. **Implemented** — `pytest tests/unit/scorebug` → 3233 cases.

The command itself, with the tool stubbed: [tests/integration/README.md](../../integration/README.md#athc-scorebug). The scorebug on real games and real videos is not tested here: [tests/ai_driven](../../ai_driven/README.md) is run by hand.

## Input

| Input | What |
|---|---|
| `data/frames/` | Real frames of the league's recordings, 616 x 480, and whole pictures of its videos on YouTube: [README](data/frames/README.md) |
| `data/clips/` | Stretches of two recordings, frame for frame, with what shows on each frame: [README](data/clips/README.md) |
| `data/names/` | Real pictures of team names from bad videos: [README](data/names/README.md) |
| `data/records/` | Real pictures of both teams' records on the stadium screen, from 144p to 1080p: [README](data/records/README.md) |
| `tests/unit/fbpro98_lge/data/` | The PNFL's real league files of 2047 and 2049 |
| `conftest.py` | The fixtures that load them; `Drawing`, a stand-in for the one window; `KnownPlaces`, a stand-in for Windows' events; `Said`, a stand-in for athc's console and its run log |
| The package's own pictures, fonts and data | `src/athc/scorebug/images`, `fonts` and `data`, as the scorebug loads them |

- Helpers are imported by their full name, as everywhere in athc: `from tests.unit.scorebug.conftest import ...`. Some test files share theirs the same way.
- Most tests draw into stand-ins. A few open real windows of their own on the desktop, or ask Windows about them: `test_sheet.py`, `test_windows.py`, `test_window_events.py`, `test_capture.py`, `test_keys.py`, `test_wake.py`. They need an unlocked PC: one of them changes the order of real windows, which Windows does not do behind its lock screen.
- The settings file, `scorebug.toml`, is never the user's own: a test names a file in its own `tmp_path`, and the `config_dir` fixture of `tests/conftest.py` gives every test a settings folder of its own.

## messages.py — what the scorebug says

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Nobody listens any more | every kind said after `disconnect` | nothing heard, nothing raises | `test_says_nothing_after_it_is_disconnected` | ☑ |
| A line for the log only | a title with `%` and `★`, and a warning, inside `about_window` | in the log as they are, at INFO and WARNING, with the tag; no callback hears them | `test_a_log_line_reaches_the_log_and_no_listener` | ☑ |
| A listener that cannot write | every listener raises `OSError`, as with the console gone | nothing raises | `test_a_listener_that_cannot_write_stops_nobody` | ☑ |
| The window's tag | every kind inside `about_window`, one inside another | `[1, process 7] ` first; the inner tag inside; none outside | `test_a_line_says_which_window_it_is_about` | ☑ |
| A text of two lines | a warning inside `about_window` | the tag on each line | `test_every_line_of_a_text_says_which_window_it_is_about` | ☑ |
| The tag after an error | an error raised inside `about_window` | no tag afterward | `test_the_tag_is_gone_after_an_error` | ☑ |
| A tag for each thread | two threads, each in its own window | each line has its own thread's tag | `test_every_thread_has_its_own_tag` | ☑ |
| The same trouble, rarely | at 0, at 10 s less 0.01, at 10 s; another subject | logged, not logged, logged; the other one at once | `test_says_the_same_trouble_only_now_and_then` | ☑ |
| The same trouble in two windows | one subject, two tags | once for each window | `test_the_same_trouble_is_said_for_each_window` | ☑ |
| An unexpected error, traced | an error with line breaks, `warn_traced` connected | `Unexpected <kind>: <text>. See <log> for details. <then>` at `warn_traced`, on one line | `test_an_unexpected_error_goes_to_whoever_keeps_its_traceback` | ☑ |
| An unexpected error, no `warn_traced` | only `warn` connected | the same line at `warn` | `test_an_unexpected_error_is_a_plain_warning_where_nobody_keeps_tracebacks` | ☑ |
| An error without a text | `OSError()` | `Unexpected OSError. See ...` | `test_an_unexpected_error_without_a_text_has_only_its_kind` | ☑ |
| Something that failed | an error with line breaks, what failed and what to do then | `<what>: <text>. <then>` at `warn_traced`, on one line; no log named | `test_a_failure_has_the_errors_text_as_its_reason` | ☑ |
| The same, an error without a text | `OSError()` | `<what>. <then>` | `test_a_failure_without_a_text_has_no_reason` | ☑ |

## wake.py — bringing news and steps to the main thread

Each runs the main loop of a real hidden Tk window.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| News from another thread | `wake()` once | `on_news` once, on the main thread | `test_news_arrives_on_the_main_thread` | ☑ |
| News before the main loop runs | `wake()` before `start` | `on_news` once it runs | `test_news_from_before_the_main_loop_is_kept` | ☑ |
| Much news at once | 100 times while the main loop is busy for 50 ms | once or twice | `test_many_wakes_at_once_are_one` | ☑ |
| Nobody waits | three times while it is busy for 300 ms | each back within 50 ms | `test_wake_never_waits` | ☑ |
| The pace of the steps | 100 each second, for half a second | 35 to 51; at most one more after the stop | `test_steps_come_at_the_rate_until_they_are_stopped` | ☑ |
| News and timers between slow steps | 20 ms each, 1000 each second | both get their turn | `test_a_slow_step_leaves_room_for_news_and_timers` | ☑ |
| Another pace while they run | 20, then 100 each second | the new one counts, in one row | `test_running_steps_take_another_rate` | ☑ |
| Steps after a stop | run, stop, run | they come again | `test_steps_come_again_after_a_stop` | ☑ |
| News on its way at the end | the main loop ends with both threads at work | closed within 2 seconds | `test_closes_at_once_with_news_on_its_way` | ☑ |
| Never started | `stop` alone | back at once | `test_one_that_never_started_closes_at_once` | ☑ |

## touchdown/show.py and bar_overlay.py — a touchdown in place of the bar

In `test_touchdown.py`, with a plain graphic of 4 seconds in the World feed's place. What each network's own looks like is in `test_touchdown_<network>.py`.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| It runs once | a touchdown that stays passed | the graphic for 4 s, then the bar with the old points, which change to the new ones | `test_it_runs_once_and_then_the_bar_is_back` | ☑ |
| Points that change in the graphic | a network that does so, as ESPN | the new points right after it | `test_points_that_changed_in_the_graphic_are_there_after_it` | ☑ |
| The next one | a score without one in between | a graphic again | `test_the_next_touchdown_has_one_too` | ☑ |
| The scorer comes later, the touchdown goes early | a name after 1 s, no touchdown after 2 s | the name from then on, to the end | `test_it_runs_to_its_end_and_takes_in_a_name` | ☑ |
| A clock goes on | another play clock meanwhile | the bar that comes back has it | `test_a_clock_goes_on_below_it` | ☑ |
| A bar that was not there | the first score, hidden, another size | no graphic | `test_none_comes_on_a_bar_that_was_not_there` | ☑ |
| Every network | all bars | each has a graphic | `test_every_network_has_one` | ☑ |
| A bar with a field of its own | FOX under the picture | the field stays behind it | `test_a_bar_beside_the_picture_keeps_its_field` | ☑ |
| Its place | above, on and under the picture | as wide as the picture, with the bar where it was | `test_it_is_as_wide_as_the_picture_and_the_bar_stays_in_place` `[P]` | ☑ |
| Cut off | a picture that is cut at column 300 | nothing beyond it | `test_nothing_of_it_is_beyond_the_edge_of_another_window` | ☑ |
| A slow first picture | one that takes 0.1 s | the next one is right after it | `test_its_time_starts_with_its_first_picture` | ☑ |
| Room in the window | NBC and Prime at the largest size, above and under | all of it fits | `test_the_window_has_room_for_it` `[P]` | ☑ |

## video/template_matching.py — words from the game's letters

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Which letters have a template | `St. Louis` and `Montréal` on the scoreboard | there, not there | `test_knows_which_letters_have_a_template` `[P]` | ☑ |
| How wide a line is | two lines of the coin toss | 130, 132 | `test_measures_a_line` | ☑ |
| Letters further apart | a name with a spacing of 0 and of 4 | 4 wider for each letter before the last | `test_spacing_moves_each_letter_further` | ☑ |
| The empty room around a word | a word centered, and from column 3 | one page for each blur; two empty rows above and under it; the word at its columns | `test_a_word_is_laid_out_with_empty_room_around_it` | ☑ |
| A word that is too wide | wider than its page, centered and from column 3 | cut off on the right | `test_what_does_not_fit_on_the_right_is_cut_off` `[P]` | ☑ |
| A name is like itself | a name in a gray area, sharpest and most blurred | 0.95 or more | `test_a_name_is_like_itself` `[P]` | ☑ |
| A shorter name | Tampa Bay shown, and Tampa | the one that is shown is more alike | `test_a_name_is_not_taken_for_a_longer_or_a_shorter_one` `[P]` | ☑ |
| An even area | black | under 0.3 | `test_an_even_area_is_like_no_name` `[P]` | ☑ |
| A template and its area | as large as the area; one row and one column larger | a likeness; -1 | `test_a_template_must_fit_into_the_area` `[P]` | ☑ |

## video/screens.py and video/reader.py — FLAG while there is a penalty

The words themselves are in `test_screens.py`, the rest in `test_penalty_reading.py`.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| The words of a penalty | a penalty at the smallest and the largest size; one in a bad stream, and the referee without one | only the penalties | `test_knows_a_penalty` `[P]`, `test_knows_a_penalty_in_a_bad_stream` `[P]` | ☑ |
| No other frame | every frame of `data/frames` | the referee and the words on those two alone | `test_no_other_frame_has_a_penalty` | ☑ |
| How well they must match | at the limit, 0.01 below | a penalty, none | `test_a_penalty_needs_a_good_match` `[P]` | ☑ |
| FLAG shows | a penalty in a bad stream; another picture of the referee | FLAG; none | `test_the_penalty_is_known_in_a_bad_stream`, `test_another_referee_is_no_penalty` | ☑ |
| The words without the referee | him painted over | no FLAG | `test_without_the_referee_the_words_are_no_penalty` | ☑ |
| Until the scoreboard | the field and a black frame, then a scoreboard; one that did not render | FLAG, then none; FLAG | `test_flag_stays_until_the_scoreboard`, `test_a_scoreboard_that_did_not_render_does_not_end_it` `[P]` | ☑ |
| Until the game goes on | a snap, a kick, halftime, a read coin toss | no FLAG | `test_flag_goes_at_the_snap`, `test_flag_goes_at_a_kick`, `test_flag_goes_at_halftime`, `test_flag_goes_at_a_read_coin_toss` | ☑ |
| It was no snap | the clock is back on the same field | FLAG again | `test_flag_is_back_if_it_was_no_snap` | ☑ |

## video/penalty_box.py — the penalty, the guilty team and the player

Three boxes cut from other videos are in `data/penalties`. The last three rows are in `test_penalty_reading.py`.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Real penalties | one, at the smallest, its own and the largest size; the picture 0.9 pixels off to each side; a box of 720 lines | all of it: name, team, player, position, number | `test_reads_all_of_a_penalty` `[P]`, `test_reads_it_where_the_picture_is_nearly_a_pixel_off` `[P]`, `test_a_box_of_a_video_of_720_lines` | ☑ |
| Other boxes | a delay of game; pass interference, with the player in the second line | no player; the player | `test_a_penalty_without_a_player`, `test_a_player_in_the_second_line` | ☑ |
| Not clear | two teams of one city; a bad stream; a black picture; a scale of 0.75 and 0.74 | no team; nothing wrong; nothing; read, nothing | `test_two_teams_of_one_city_leave_the_team_open`, `test_an_unread_city_is_nobody` `[P]`, `test_nothing_is_wrong_in_a_bad_stream` `[P]`, `test_a_black_picture_says_nothing`, `test_a_small_picture_is_not_read` `[P]` | ☑ |
| The name of the penalty | the game's 17; wrong letters; none; at the limit and 0.01 below | as the networks write it; found; empty; found, empty | `test_knows_every_penalty_of_the_game` `[P]`, `test_finds_the_penalty` `[P]`, `test_a_penalty_must_be_close_enough` `[P]` | ☑ |
| The player in the text | both lines; numbers 1, 99, 0, 100 and an unclear one; none | number and name; no number; nothing | `test_finds_the_player` `[P]` | ☑ |
| The player in the lists | in the team, in another one, in none; both limits at and 0.01 past them | found, found, nobody; found, nobody | `test_knows_a_player` `[P]`, `test_a_player_in_no_list_is_nobody` `[P]`, `test_a_player_must_be_clear` `[P]` | ☑ |
| A teammate and another player | the other one closer by the limit, and by 0.01 less | the other; the teammate | `test_a_teammate_counts_unless_another_is_clearly_closer` `[P]` | ☑ |
| First and last name | one, two and three words, initials, Jr. | split | `test_splits_a_name` `[P]` | ☑ |
| Look by look | looks that each tell a part; looks that tell nothing | filled in, the number once two say the same; six looks, no seventh | `test_a_later_look_fills_in_what_is_missing`, `test_it_is_only_read_so_often` | ☑ |
| With FLAG | a penalty, then the scoreboard | the penalty, then none | `test_the_penalty_comes_with_the_flag_and_goes_with_it` | ☑ |
| Two in a row | another penalty while FLAG is still up | the second one | `test_the_next_penalty_is_read_anew` | ☑ |
| The width | results of a play before the penalty | read as wide as those | `test_the_penalty_is_read_as_wide_as_the_last_results` | ☑ |

## video/play_results.py — the down in the results of a play

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| The down in a text | every wording, as it should be and as really read; 1, 0, 99 and 100 yards; too little left of a word; no down | the down, the yards and the city, or none | `test_finds_the_down` `[P]` | ☑ |
| How close the wording must be | 0.8, and just below | the down, none | `test_the_wording_must_be_close_enough` `[P]` | ☑ |
| How clear the word for the down must be | 0.7 and 0.69 close, 0.2 and 0.19 ahead | the down, none | `test_the_word_for_the_down_must_be_clear` `[P]` | ☑ |
| The team of a city | cities as really read, one city twice, two that are much alike; 0.6 and 0.59 close, 0.1 and 0.09 ahead | the visitors, the home team or neither | `test_tells_the_team_by_its_city` `[P]`, `test_the_team_must_be_close_enough_and_closer` `[P]` | ☑ |
| Real results | one frame of each kind at three sizes, each at the right place and a pixel off to each side | the right down and team, or none for those without | `test_reads_the_down_off_the_picture` `[P]` | ☑ |
| Other recordings | one of 1080 lines; two that are half a percent too wide; text in the game's own sharp pixels | the right down | `test_reads_a_recording_of_1080_lines`, `test_reads_a_recording_that_is_too_wide` `[P]`, `test_reads_the_games_own_sharp_pixels` `[P]` | ☑ |
| A blurry picture | the same frames at three small sizes, squeezed twice; both limits, and one past each | right, or not told; read, not read | `test_in_a_blurry_video_nothing_wrong_is_told` `[P]`, `test_a_blurry_text_that_fits_poorly_is_not_read` `[P]` | ☑ |
| The mouse pointer on the text | a grid of places around the down of one frame; eight places that were read wrong before; on a button; between two words | right, or not told; the last one right | `test_under_the_mouse_pointer_the_down_is_right_or_not_told` `[P]`, `test_what_the_mouse_pointer_covers_is_not_guessed` `[P]`, `test_lines_up_with_the_mouse_pointer_on_a_button` `[P]`, `test_the_mouse_pointer_between_two_words_hides_nothing` | ☑ |
| What the pointer covers | 39 and 41 % of a letter; two and three columns from a digit; a space; colors that are 54 and 56 off | known, unknown; unknown, known; a space; found, not found | `test_what_the_pointer_covers_is_unknown` `[P]`, `test_the_pointer_must_have_about_its_colors` `[P]` | ☑ |
| The player's controls | over the field below the results | right, or not told | `test_under_the_players_controls_the_down_is_right_or_not_told` `[P]` | ☑ |
| Nothing to read | the field, a black frame, a penalty; a picture of 0.74 and of 0.75; the buttons at the limit and 0.01 below | none; none, read; found, not found | `test_reads_nothing_without_the_buttons` `[P]`, `test_a_small_picture_is_not_read` `[P]`, `test_lining_up_needs_a_good_match` `[P]` | ☑ |
| Lining up | half a percent narrower | that width | `test_lines_up_the_width_too` `[P]` | ☑ |
| Which letters read | no down with the first set; a text that is not clear | the next set at the next look; no other set | `test_each_look_at_a_text_that_tells_no_down_tries_other_letters`, `test_a_text_that_is_not_clear_is_not_tried_with_other_letters` `[P]` | ☑ |
| How many texts are read | a down in the sixth one, and in the seventh | told, not told | `test_reads_six_times_for_one_report_at_most` `[P]` | ☑ |
| Parts that do not go together | a first down without a team, with 10 yards and goal to go; with 5, 20, 4, 6 and 18 yards; a team with other yards or another down | told only with 5 and 20 yards | `test_a_first_down_that_names_no_team_is_not_told` `[P]`, `test_a_first_down_again_after_a_penalty_names_no_team` `[P]`, `test_what_does_not_go_with_a_new_first_down_is_not_told` `[P]` | ☑ |
| The same text again | one digit that gets clear; a spot that changes by 15 and by 16 | read again; the same, another | `test_a_text_that_gets_clear_is_read_again`, `test_how_much_of_a_text_may_change` `[P]` | ☑ |

## video/reader.py — the new down at the results of a play

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| The new down | real results for either team, twice each | the old down, then the new one and its team | `test_the_new_down_shows_with_the_second_frame_that_says_it` `[P]` | ☑ |
| After a penalty | FLAG, then results | FLAG until the new down, never the old one | `test_from_flag_it_goes_straight_to_the_new_down` | ☑ |
| After a kickoff | results with a down | an ordinary down; the clocks as they were | `test_after_a_kickoff_it_is_an_ordinary_down_again` | ☑ |
| Results that change nothing | a touchdown; a first down of two teams of one city; a single frame | the old down, or FLAG | `test_results_without_a_down_change_nothing` `[P]`, `test_a_first_down_whose_team_cannot_be_told_changes_nothing` `[P]`, `test_results_for_a_single_frame_change_nothing` `[P]` | ☑ |
| Two looks in a row | different, none in between, the same; one city read in two ways | only the last two count; they agree | `test_two_looks_in_a_row_must_agree`, `test_the_team_counts_and_not_how_its_city_was_read` | ☑ |
| How long it looks | a down that gets clear after 50 pictures; no score yet | told; none | `test_a_down_that_gets_clear_late_is_told`, `test_before_a_score_is_known_no_results_are_read` | ☑ |
| Another report | after the field, right after a scoreboard, and after the window was out of sight | looks again | `test_each_report_has_six_reads`, `test_after_a_scoreboard_a_report_is_a_new_one`, `test_what_was_out_of_sight_comes_back_with_a_new_report` | ☑ |
| The next scoreboard | with a down, a kickoff | what it says | `test_the_next_scoreboard_has_the_last_word` `[P]` | ☑ |
| A scoreboard whose down is not clear | right after the results; the next one; after a snap; after one that was none | the down of the results; none; none; that of the results | `test_a_scoreboard_whose_down_is_not_clear_keeps_that_of_the_results` `[P]`, `test_a_snap_forgets_what_the_results_said`, `test_no_snap_brings_back_what_the_results_said` | ☑ |
| Hidden at the snap | a play, then results | back with the new down | `test_hidden_at_the_snap_it_is_back_with_the_new_down` | ☑ |

## new_score — the points after a score

The shared part is in `test_new_score.py`, and each network has a file of its own, such as `test_new_score_cbs.py`.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| What is a new score | 1 and 8 more points for either team; 0, 9, fewer, both teams; another team | the team that scored; none | `test_one_team_scores_one_to_eight_points` `[P]`, `test_another_game_is_no_new_score` | ☑ |
| From start to end | a field goal | it runs once, and ends with the new bar | `test_a_new_score_runs_once_and_ends_with_the_new_bar` | ☑ |
| Another score meanwhile | an extra point during a touchdown; points that are taken back | it starts over; gone at once | `test_the_next_score_starts_over`, `test_a_score_that_is_taken_back_is_gone_at_once` | ☑ |
| No animation | a bar that was away, in another size, under a flag | the new points at once | `test_a_bar_that_was_away_has_the_new_score_at_once`, `test_a_bar_in_another_size_has_the_new_score_at_once`, `test_under_a_flag_the_new_score_is_just_there` | ☑ |
| A name that is read meanwhile | a team without one, then Miami | its own logo from then on | `test_a_team_whose_name_is_read_meanwhile_gets_its_own_logo` | ☑ |
| What else goes on | a kickoff at the same moment; a clock; a time-out; the tab of a two-point play | beside it; not drawn again; drawn in the background; still there | `test_a_new_down_goes_on_below_it`, `test_it_goes_on_with_what_else_is_new_once_that_is_drawn`, `test_the_tab_of_a_two_point_play_stays_above_it` | ☑ |
| What flies out of the bar | arrows beside either team; a bar that is cut off | beside that team, the bar in its place; cut off at the same place | `test_what_flies_out_is_beside_the_team_and_moves_nothing` `[P]` | ☑ |
| A side without a part | the points, the logo, the record, the name, the timeouts | only that side differs | `test_a_part_of_a_side_can_be_left_out` `[P]` | ☑ |
| Every network | 1, 2, 3, 6, 7 and 8 points; the smallest bar | from the old bar to the new one; drawn | `test_every_network_goes_from_the_old_score_to_the_new_one` `[P]`, `test_the_smallest_bar_changes_its_score_too` `[P]` | ☑ |
| Each network's own | both teams, one, two and three digits, several widths | no jump at either end, nothing beside the points changes, and what that network shows in between | `test_new_score_cbs.py`, `test_new_score_espn.py`, `test_new_score_fox.py`, `test_new_score_nbc.py`, `test_new_score_netflix.py`, `test_new_score_prime.py`, `test_new_score_world.py` | ☑ |

## league.py — the teams' records from the league file

Each on a copy of a real file as `PNFL.lge`, in the test's own folder.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| A title's season and week: week 1, 16, 17 and 19; 20 and 0; the two teams in another week | 2047 after the Super Bowl | both records after the week before, 0-0 in week 1, the whole season's in the playoffs; None | `test_a_title_tells_the_game` `[P]` | ☑ |
| The home team first | the same | each record with its team | `test_each_record_stays_with_its_team_whoever_is_at_home` | ☑ |
| The season before the file's | the same, with a week and without | None | `test_another_season_has_no_records` `[P]` | ☑ |
| No title: both games of two teams that meet twice, one of them to come; a game that is over, asked for the other way around; round 2 after a game in the season; the final | 2049 after week 14, 2047 after round 1 and after the Super Bowl | the next game's at that place, or else the last one's there | `test_without_a_title_it_is_their_next_game_or_else_their_last` `[P]` | ☑ |
| A season without a week | 2047 after the Super Bowl | their last game's | `test_a_season_without_a_week_is_enough` | ☑ |
| Week 16 in a file after week 14 | 2049 after week 14 | None | `test_a_file_that_is_behind_has_no_records` `[P]` | ☑ |
| Cities without nicknames, in any letters | 2047 | found | `test_a_team_is_known_by_its_city_if_it_has_no_nickname` | ☑ |
| `Visitor`, our city with a nickname of no team here | 2047 | None, at home or away | `test_a_team_that_is_not_in_the_league_has_no_records` `[P]` | ☑ |
| Two teams of one city | 2047 with the Raiders moved to Denver | None by the city, found by the nickname | `test_a_city_of_two_teams_does_not_tell_which` | ☑ |
| `niners` | 2047 | the 49ers | `test_a_short_nickname_is_the_team_too` `[P]` | ☑ |
| Two teams that never met | 2047 | None | `test_two_teams_that_do_not_meet_have_no_records` `[P]` | ☑ |
| Another file between two games | 2049 after week 14, then 15 | None, then records | `test_the_file_is_read_anew_for_each_game` | ☑ |
| A file that cannot be opened | asked twice, inside a window's tag | None, and one `WARN <path>: <reason>` without the tag; found again once it can be opened | `test_a_file_that_the_game_is_writing_is_told_once` | ☑ |
| Two different troubles | no file, then an empty one | a line for each | `test_each_trouble_has_its_own_line` | ☑ |
| The settings name a league and its folder | `athc.toml`, `league.toml` | that file, and its records | `test_opens_the_file_that_the_settings_name` | ☑ |
| The command names a file | 2047, a broken `athc.toml` | that file, and its records; nothing said | `test_a_file_that_is_named_is_the_one_that_is_read` | ☑ |
| The command names a league | another one is set | the file of the one that is named | `test_a_league_that_is_named_is_the_one_that_is_read` | ☑ |
| The command names none | nothing, a blank name | None; nothing said | `test_none_is_named` `[P]` | ☑ |
| A named league that cannot be read | no file; an empty one; no such league; one without `path`; one without a file | raises, and no warning | `test_a_named_file_or_league_must_be_there` | ☑ |
| No `athc.toml` | settings | `Running without league file.` | `test_no_league_is_no_trouble` `[P]` | ☑ |
| No `path`; two unknown names in `league.toml`; a broken `athc.toml` | settings | None, and a `WARN` for each line as athc words it | `test_a_league_without_its_folder_is_told`, `test_every_line_of_broken_settings_is_told`, `test_a_broken_athc_toml_is_told` | ☑ |

## video/records.py — the teams' records from the stadium screen

`drawn` = a record put together from the game's digits on the photo of a real stadium screen. `likeness replaced` = the test says how alike each record is.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Real records with the week, at 144p | `data/records` | both right | `test_reads_real_records_with_the_week` `[P]` | ☑ |
| Real records without the week, one of each quality from 144p to 1080p | `data/records` | both right; at 144p both right or both None | `test_reads_real_records_without_the_week` `[P]` | ☑ |
| 0-0: no week, week 0, 1 and 20; week 17 and 19 | `data/records`, a playoff game | 0-0; None | `test_0_0_is_a_record_but_not_in_the_playoffs` `[P]` | ☑ |
| The stadium screens at their own size, one also at 0.7 and 2.25, without the week | `data/frames` | both right | `test_reads_the_stadium_screen_at_every_size` `[P]` | ☑ |
| The stadium screens in a bad stream, with the week | `data/frames` | both right | `test_reads_the_stadium_screen_in_a_bad_stream` `[P]` | ☑ |
| A wrong week in the title | 48W12 as week 5 | 9-2 and 6-5 | `test_a_wrong_week_in_the_title_is_overruled` | ☑ |
| Only the photo | a stadium screen without its records | None | `test_places_without_a_record_read_as_nothing` | ☑ |
| Every digit at each place, 15-0, 1-11, 7-6-2 | drawn, with the week and without | read | `test_reads_every_record_that_there_can_be` `[P]` | ☑ |
| 16 games, three ties | drawn | not read as themselves | `test_a_record_that_there_cannot_be_is_not_read_as_itself` `[P]` | ☑ |
| The best record alone has another number of games than the other team's | likeness replaced | the best pair | `test_two_records_are_read_together` | ☑ |
| A pair at 0.8 and 0.799; ahead by 0.02 and 0.019, for either team | likeness replaced | read; None | `test_both_of_a_pair_must_be_alike_enough` `[P]`, `test_both_of_a_pair_must_be_ahead` `[P]` | ☑ |
| With the week, one at 0.8 and 0.799; ahead by 0.01 and 0.009 | likeness replaced | read; that one None and the other read | `test_with_the_week_each_record_must_be_alike_enough` `[P]`, `test_with_the_week_each_record_must_be_ahead` `[P]` | ☑ |
| A pair of another week, ahead by 0.03 and 0.029, for either team | likeness replaced | the pair; the week's | `test_a_pair_must_be_further_ahead_to_overrule_the_week` `[P]` | ☑ |
| Week 16 | likeness replaced | records of 15 games | `test_in_the_last_week_a_team_has_15_games` | ☑ |

## The files that came with the scorebug

| File | What it covers | Input | Tests |
|---|---|---|---:|
| `test_app.py` | `run` and `App`: which windows get a scorebug, the shortcuts and the active window, the look that is saved, when the score bug shows, hides, fades and is covered, the notices, the game itself beside videos, its full screen and its message boxes, every line that is said and which ones are for the log only, errors in one window, the league file's records before the stadium screen's | stand-ins for the windows, the overlays, the watcher and the league; real clips | 183 |
| `test_bars.py` | Every network's bar drawn: its texts, colors, timeouts, each modern logo's own size and place, play clock, kickoffs, tries, overtime, its straight edges; the teams' records, where each network has them, in what color, what lies behind them and what they stay off; the pictures and fonts that come with the program | the package's pictures | 316 |
| `test_changes.py` | How each network brings in a new down, picture by picture | the package's pictures | 113 |
| `test_bar_overlay.py` | A bar at its place in the one window, at every size and place, with its changes running | `Drawing` | 73 |
| `test_overlay.py`, `test_notice.py`, `test_letters.py` | The plain text style, the notices, and their letters; what a down and a record read as | `Drawing` | 49 |
| `test_sheet.py` | The one see-through window: what it keeps, where it lies, what it hands Windows | a real window | 25 |
| `test_settings.py` | The settings file, `scorebug.toml`: made with the usual shortcuts, the user's shortcuts, the missing ones added, those of earlier versions ignored, every mistake told at once and the file left as it is, the look kept and the rest left alone, a save that is refused | a file in the test's own folder | 21 |
| `test_look.py` | Every change of the look, its limits, and what is saved and read back | the test's settings folder | 41 |
| `test_keys.py` | Reading a shortcut; the hotkeys, asked of Windows for real | Windows | 16 |
| `test_colors.py` | Each network's own team colors; when CBS changes one of two that are too alike, and to what; its two teams in their dark color at home; the white teams of CBS and NBC with their dark texts; the glow and the tinted texts on NBC; what Prime has behind some logos; the Rams' two logos | the package's pictures | 44 |
| `test_teams.py`, `test_names.py` | Which team a city and a title stand for, its colors and pictures; the list of teams; reading every team on the scoreboard and on the stadium screen, real names at every size and in bad videos; settling on the names | `data/names`, `data/frames` | 302 |
| `test_sources.py`, `test_windows.py`, `test_window_events.py`, `test_capture.py` | Which windows can show a game; the season and the week in a title; what is asked of Windows about windows, screens and events; a real capture | real windows the tests open | 92 |
| `test_scoreboard.py`, `test_situation.py`, `test_tracker.py` | Reading the score, the quarter, the time, the timeouts, the down and both clocks off real frames; keeping the last good score, and the down of a play's results | `data/frames` | 199 |
| `test_screens.py`, `test_toss.py`, `test_pause.py` | Knowing the game's other screens, at several sizes: halftime, results, menus, the referee, the report of a play, an injury, the stadium, its teams and the places of their records, the coin toss and who chose what, the pauses; a game that keeps its records | `data/frames` | 301 |
| `test_locate.py`, `test_youtube.py`, `test_game_in_video.py` | Finding the game's picture in a window and in a video, and cutting from it | `data/frames` | 103 |
| `test_clock.py`, `test_reader.py`, `test_field.py`, `test_snap.py` | Our own clocks between two score screens, the field, the snap and the kick, frame for frame; the names that show | `data/frames`, `data/clips` | 217 |
| `test_watcher.py` | The driver: from captured frames to the display, its threads and its errors | `data/frames`, a stand-in for the capture | 66 |
| `test_own_window.py` | The game's own window: known by its title and its program; where its picture is, worked out from the window; when the window is asked about again; full screen and the small screen; frames read at that place, with no search; the game's own pixels | `data/frames`, a stand-in for Windows | 28 |
| `test_chrome.py`, `test_chrome_watcher.py`, `test_chrome_app.py` | Where the video is in Chrome, by a stand-in for Chrome's answers; the driver that goes by them; all of it from the window to what shows | `data/frames`, stand-ins | 111 |

## Not covered here

- A real game and a real video: the hand-run test.
- The tools in `tools/scorebug`: their pictures are compared with the committed ones.
