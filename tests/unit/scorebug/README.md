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
| The words at the end of a quarter | a quarter, a half and regulation, at the smallest and the largest size and in a bad stream; the end of the game; every other frame; a match at the limit and just below | only the three | `test_knows_the_end_of_a_quarter` `[P]`, `test_knows_the_end_of_a_quarter_in_a_bad_stream` `[P]`, `test_no_other_frame_has_the_end_of_a_quarter`, `test_the_end_of_a_quarter_needs_a_good_match` `[P]` | ☑ |
| No other frame | every frame of `data/frames` | the referee and the words on those two alone | `test_no_other_frame_has_a_penalty` | ☑ |
| How well they must match | at the limit, 0.01 below | a penalty, none | `test_a_penalty_needs_a_good_match` `[P]` | ☑ |
| FLAG shows | a penalty in a bad stream; another picture of the referee | FLAG; none | `test_the_penalty_is_known_in_a_bad_stream`, `test_another_referee_is_no_penalty` | ☑ |
| The words without the referee | him painted over | no FLAG | `test_without_the_referee_the_words_are_no_penalty` | ☑ |
| Until the scoreboard | the field and a black frame, then a scoreboard; one that did not render | FLAG, then none; FLAG | `test_flag_stays_until_the_scoreboard`, `test_a_scoreboard_with_nothing_to_read_does_not_end_it` | ☑ |
| The scoreboard was missed | the field up for 0.35 s and for 0.36 | FLAG; none, and no down | `test_flag_ends_when_the_teams_line_up_though_no_scoreboard_came` | ☑ |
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
| Read beside the pictures | the penalty again and the field, a scoreboard, and the next penalty, each before the box is read; the same picture until all is known | the penalty once it is read; none; the next one's; all of it, without another picture | `test_the_next_pictures_do_not_wait_for_a_penalty`, `test_a_penalty_that_comes_after_its_flag_is_too_late`, `test_a_penalty_that_comes_after_the_next_one_does_not_count`, `test_a_penalty_is_looked_at_again_until_all_is_known` | ☑ |

## video/play_results.py — the down and the kick in the results of a play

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
| Which letters read | a down with the last set, and with the first; a text that is not clear | all three are tried; only the first; no other set | `test_a_text_that_tells_no_down_is_tried_with_all_letters`, `test_the_first_letters_that_tell_a_down_are_enough`, `test_a_text_that_is_not_clear_is_not_tried_with_other_letters` `[P]` | ☑ |
| How often a text is read | a down in the sixth read, and in the seventh; three texts that no letters can read | told, not told; six reads | `test_reads_six_times_for_one_report_at_most` `[P]`, `test_the_last_read_is_the_sixth_in_the_middle_of_a_text_too` | ☑ |
| A good kick | field goals and extra points, as they should be and as really read; a wide, a blocked and a called back one, a kickoff, no team, neither of the two kinds | the points and the city; nothing | `test_finds_a_good_kick_in_a_text` `[P]`, `test_a_good_kick_is_told_by_the_first_letters` | ☑ |
| A touchdown | as it should be and as really read; a first down, and one that is called back | the city; nothing | `test_finds_whose_touchdown_it_was` `[P]` | ☑ |
| Parts that do not go together | a first down without a team, with 10 yards and goal to go; with 5, 20, 4, 6 and 18 yards; a team with other yards or another down | told only with 5 and 20 yards | `test_a_first_down_that_names_no_team_is_not_told` `[P]`, `test_a_first_down_again_after_a_penalty_names_no_team` `[P]`, `test_what_does_not_go_with_a_new_first_down_is_not_told` `[P]` | ☑ |
| The same text again | one digit that gets clear; a spot that changes by 15 and by 16 | read again; the same, another | `test_a_text_that_gets_clear_is_read_again`, `test_how_much_of_a_text_may_change` `[P]` | ☑ |

## video/reader.py — the new down at the results of a play

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| The new down | five real results | the new down and its team with the first picture | `test_the_new_down_shows_with_the_first_frame_that_says_it` `[P]`, `test_results_for_a_single_frame_are_enough` | ☑ |
| After a penalty | FLAG, then results | FLAG until the new down, never the old one | `test_from_flag_it_goes_straight_to_the_new_down` | ☑ |
| After a kickoff | results with a down | an ordinary down; the clocks and the score as they were | `test_after_a_kickoff_it_is_an_ordinary_down_again` | ☑ |
| Results that change nothing | a touchdown; a first down of two teams of one city | the old down, or FLAG | `test_results_without_a_down_change_nothing`, `test_a_first_down_whose_team_cannot_be_told_changes_nothing` `[P]` | ☑ |
| A city with wrong letters | one of the two teams' | that team has the ball | `test_the_team_counts_and_not_how_its_city_was_read` | ☑ |
| Read beside the pictures | the field, a scoreboard with a down and one without, one whose down is not clear, a snap, one that was none, and other results, each before the text is read | the new down once it is read; the scoreboard's; the new one, and it stays; none; the new one; none; no second look meanwhile | `test_the_next_pictures_do_not_wait_for_the_results`, `test_results_that_come_after_the_scoreboard_are_too_late` `[P]`, `test_results_still_count_after_a_scoreboard_whose_down_is_not_clear`, `test_results_that_come_after_the_snap_are_too_late` `[P]`, `test_only_the_last_results_count`, `test_a_text_that_told_nothing_makes_room_for_the_next_look` | ☑ |
| A good kick | a real field goal; an extra point of either team, and one without the scoreboard after its touchdown; a team that cannot be told; the same results again, also after the scoreboard of the kickoff; read after a scoreboard, whether its down is clear or not | the points, a kickoff next; to the team that kicked, no point; nothing; once; nothing more | `test_a_good_field_goal_counts_with_the_results`, `test_an_extra_point_goes_to_the_team_that_kicked` `[P]`, `test_an_extra_point_needs_its_touchdown`, `test_a_kick_whose_team_cannot_be_told_gives_no_points`, `test_a_kick_counts_once_though_the_video_is_wound_back_to_it` `[P]`, `test_a_kick_that_the_scoreboard_had_already_gives_nothing_more` `[P]` | ☑ |
| A touchdown | a real one, after a penalty and up for several pictures; of either team; two teams of one city; an extra point right after it; the same results again, and after the scoreboard | six points for the team that it names, and an extra point is next; none; seven in all; only once | `test_a_touchdown_counts_with_the_results`, `test_a_touchdown_goes_to_the_team_that_scored` `[P]`, `test_a_touchdown_whose_team_cannot_be_told_gives_no_points`, `test_a_touchdown_and_its_extra_point_need_no_scoreboard`, `test_a_touchdown_counts_once` | ☑ |
| What came while a text was read | more pictures of the same results; then the field | the newest one is looked at; none | `test_what_came_while_a_text_was_read_is_looked_at_after_it`, `test_nothing_is_looked_at_again_once_the_results_are_gone` | ☑ |
| How long it looks | a down that gets clear after 50 pictures; no score yet | told; none | `test_a_down_that_gets_clear_late_is_told`, `test_before_a_score_is_known_no_results_are_read` | ☑ |
| Another report | after the field, right after a scoreboard, and after the window was out of sight | looks again | `test_each_report_has_six_reads`, `test_after_a_scoreboard_a_report_is_a_new_one`, `test_what_was_out_of_sight_comes_back_with_a_new_report` | ☑ |
| The next scoreboard | with a down, a kickoff | what it says | `test_the_next_scoreboard_has_the_last_word` `[P]` | ☑ |
| A scoreboard whose down is not clear | right after the results; the next one without a play; after a snap; after one that was none | the down of the results; the same; none; that of the results | `test_a_scoreboard_whose_down_is_not_clear_keeps_that_of_the_results` `[P]`, `test_a_snap_forgets_what_the_results_said`, `test_no_snap_brings_back_what_the_results_said` | ☑ |
| After a time-out | a second scoreboard whose down, or whose ball, is not clear; the same after a play and after a penalty | the one from before; no down | `test_a_scoreboard_after_a_time_out_keeps_the_down_if_its_own_is_not_clear`, `test_a_scoreboard_whose_ball_is_not_clear_keeps_the_team`, `test_a_down_from_before_a_play_or_a_penalty_is_not_kept` `[P]` | ☑ |
| Hidden at the snap | a play, then results | back with the new down | `test_hidden_at_the_snap_it_is_back_with_the_new_down` | ☑ |

## kick — the distance of a field goal, and the wind

The shared part is in `test_kick.py`, with a plain tab in ESPN's place, and each network has a file of its own, such as `test_kick_cbs.py`.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| From start to end | a field goal that is passed, then not any more | it comes, rests as one picture, goes, and leaves the bar as it was | `test_the_tab_comes_stays_and_goes` | ☑ |
| Over too soon | gone before it has come in | it comes in first | `test_one_that_is_over_too_soon_comes_in_first` | ☑ |
| No animation | a bar that was away | it is just there | `test_it_is_just_there_on_a_bar_that_was_away` | ☑ |
| Where it is | room above and beside the bar; the usual and the largest size; a cut-off column in a bar and beside a small one | the bar does not move; nothing beside the picture; cut off at the same place; the area has it too | `test_the_bar_stays_where_it_was`, `test_nothing_is_beside_the_picture` `[P]`, `test_it_is_cut_off_at_the_same_place_as_the_bar` `[P]`, `test_the_area_has_what_is_above_the_bar` `[P]` | ☑ |
| What is not shown | a flag; no distance; a network without wind | nothing of it | `test_a_flag_takes_its_place`, `test_without_a_distance_there_is_no_tab`, `test_a_network_without_wind_never_shows_it` | ☑ |
| Both at once | one place for both; the wind while the tab goes; room for both | the wind for its time, painted once, then the tab; the wind after the tab; both together | `test_the_tab_waits_for_the_wind_in_its_place`, `test_a_wind_at_rest_is_not_painted_again_while_the_tab_waits`, `test_the_wind_waits_for_a_tab_that_goes`, `test_both_are_there_at_once_where_there_is_room` | ☑ |
| With a flag or a touchdown | a flag that comes, where it needs the same place, and that goes; a touchdown | gone, at once there; back once the flag is gone; not back after the graphic | `test_it_is_gone_at_once_where_a_flag_needs_its_place`, `test_it_waits_until_a_flag_is_gone`, `test_it_does_not_come_back_after_a_touchdown` | ☑ |
| With new points | every network, more points while the tab goes | the tab is still there at first, and the plain new bar at the end | `test_new_points_come_while_the_tab_goes` `[P]` | ☑ |
| Each network's own | both teams, several widths | the bar as it was before and after, the tab at the right team in its color | `test_kick_cbs.py`, `test_kick_espn.py`, `test_kick_fox.py`, `test_kick_nbc.py`, `test_kick_netflix.py`, `test_kick_prime.py`, `test_kick_world.py` | ☑ |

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

## video/situation.py and video/reader.py — a new quarter

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| The end of a quarter | a play that ends at 0:00: the referee, the results, halftime, the end of the game | 0:00 and the same quarter | `test_the_end_of_a_play_at_zero_turns_nothing` `[P]` | ☑ |
| The referee ends a quarter | with our clock at 0:01: a quarter, a half, regulation; the end of the game | 0:00 with his first picture, and the same quarter; the time stays | `test_the_referee_ends_the_quarter_at_zero` `[P]`, `test_the_end_of_the_game_leaves_the_time` | ☑ |
| The start of a game | nothing read yet | before the 1st quarter, at 15:00 | `test_a_game_starts_before_the_1st_quarter_at_15_minutes` | ☑ |
| The box after a coin toss | after quarter 0, 2 and 4 and with none known, its box up for many pictures; after the 1st, the 3rd and overtime | the next one at 15:00, once; the same one at 15:00; three timeouts, two in overtime; the kicker's ball; the score stays | `test_a_coin_toss_starts_the_next_quarter_once` `[P]`, `test_no_coin_toss_follows_any_other_quarter` `[P]`, `test_after_a_coin_toss_the_team_that_kicks_has_the_ball` `[P]`, `test_the_second_half_starts_with_its_box_and_keeps_the_score`, `test_overtime_starts_with_its_box`, `test_the_time_that_was_counted_does_not_come_off_the_next_quarter` | ☑ |
| The scoreboard comes next | a game that is played again, left in the 4th quarter | its score, quarter and time, with one picture | `test_the_scoreboard_after_a_coin_toss_says_all_of_it` | ☑ |
| A lower score | read once, also in a paused window | it counts | `test_every_score_counts_from_a_single_frame` `[P]`, `test_a_lower_score_counts_at_once` `[P]` | ☑ |
| The field's clock | in the middle of a quarter and at 0:00: 0:00, 5:01 and 15:00; after the referee ended a quarter | our time, and the same quarter | `test_the_field_clock_never_changes_the_quarter` `[P]`, `test_the_field_after_the_end_of_a_quarter_leaves_it` | ☑ |
| A scoreboard without a score | real ones of the 2nd quarter and of overtime with their totals wiped out; after a penalty | what is clear on it counts, the score and the rest stay; no FLAG once the down is known | `test_what_is_clear_on_a_scoreboard_without_a_score_counts` `[P]`, `test_the_play_clock_counts_without_a_score`, `test_of_a_half_drawn_score_screen_only_what_is_clear_counts`, `test_a_scoreboard_with_a_down_and_no_score_ends_it` | ☑ |

## video/background.py and video/watcher.py — nothing waits for the reading

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Long texts | two jobs; an error while one is read, and while it is handed over; a stop | one after the other, handed over under the lock; nothing handed over, and the next one; none after it | `test_reads_one_after_the_other_and_hands_it_over_under_the_lock`, `test_an_error_hands_over_nothing_and_ends_nothing`, `test_an_error_while_it_is_handed_over_ends_nothing`, `test_nothing_is_read_after_it_was_stopped` | ☑ |
| Without a thread | a job; one with an error | there at once; the error | `test_without_a_thread_it_is_there_at_once` | ☑ |
| The stadium screen | not drawn yet at first; an error | the newest picture is read after it; tried again | `test_the_stadium_screen_is_read_beside_the_pictures`, `test_a_stadium_screen_that_could_not_be_read_is_tried_again` | ☑ |
| Pictures that wait | three before any is read, in the same memory | each one, in order, with when it came | `test_every_picture_waits_until_it_is_read` | ☑ |
| How many wait | 8 and 9 | all; all but the oldest | `test_so_many_pictures_wait_at_most` `[P]` | ☑ |
| Pictures that are left out | of the last video; while the window rests; after it closed | not read | `test_a_picture_of_the_last_video_is_not_read_into_the_next_one`, `test_while_it_rests_no_picture_waits`, `test_nothing_is_read_any_more_once_it_is_closed` | ☑ |
| The next game, and one from before | a new one, one that is back, one after the main menu, one that is put away | each reads beside the pictures; the last one no more | `test_a_started_watcher_reads_beside_the_pictures` | ☑ |
| When a picture came | read later; before, in and after a pause | that moment counts; the time never goes back behind a pause | `test_the_time_that_a_picture_waited_does_not_count`, `test_a_picture_counts_from_when_it_came` `[P]` | ☑ |

## video/board_details.py — the yard line, the wind and the situation numbers

| Scenario | Input | Expected | Test | Done |
| :--- | :--- | :--- | :--- | :---: |
| Real scoreboards | six frames, also of other games, and one at three player sizes | the yard line, whose it is, the wind and both numbers; none for a red number that is not clear | `test_reads_real_scoreboards` `[P]`, `test_reads_them_at_any_player_size` `[P]` | ☑ |
| The yard line | 1 and 50; a match and a lead at the limit and right below; 0 | the number; none | `test_the_yard_line_must_be_clear` `[P]` | ☑ |
| Whose it is | the upper or the lower arrow red, at the limit and right below; neither, and both | the visitors' or the home team's; nobody's | `test_the_red_arrow_tells_whose_yard_line_it_is` `[P]`, `test_gray_is_not_red` | ☑ |
| Situation numbers and directions | 1, 88, 2000 and 2520, sharp and with little color; all eight directions | themselves | `test_every_situation_number_reads_back_as_itself` `[P]`, `test_every_wind_direction_reads_back_as_itself` | ☑ |
| A text that is not clear | a match and a lead at the limit and right below | none | `test_a_text_must_be_clear` | ☑ |
| Kept | a blurry picture of the same scoreboard, a new one, one without a score; results, a coin toss | nothing is lost; only the wind stays | `test_a_later_picture_of_the_same_scoreboard_loses_nothing`, `test_they_are_kept_with_the_rest_of_the_scoreboard`, `test_after_a_play_only_the_wind_still_counts` `[P]` | ☑ |

## video/mishaps.py, video/video_time.py and video/watcher.py — the log of a game

| Scenario | Input | Expected | Test | Done |
| :--- | :--- | :--- | :--- | :---: |
| A game that is read well | plays, a touchdown, an extra point and a kickoff; real frames | no line but that of its video | `test_a_game_that_is_read_well_tells_nothing`, `test_logs_each_video_once_and_nothing_of_a_game_that_goes_well` | ☑ |
| No scoreboard | before a play; a snap that was none; after a coin toss | told once the play is over; nothing; told | `test_a_play_without_a_scoreboard`, `test_what_was_no_snap_needs_no_scoreboard`, `test_a_kickoff_after_a_coin_toss_needs_one_too` | ☑ |
| Not readable | a scoreboard that never gets clear, and one that does; results with and without a down; a penalty | its parts that were never clear; the new down; the penalty | `test_a_scoreboard_that_was_never_clear`, `test_what_gets_clear_in_time_was_read`, `test_results_that_could_not_be_read` `[P]`, `test_results_without_a_down_are_no_mistake`, `test_results_that_tell_no_down_are_no_mistake`, `test_a_penalty_that_could_not_be_read` | ☑ |
| Wrong until the scoreboard | quarters and clocks, 4 and 5 seconds off; scores; a down and a ball that the results told, and ones that nothing told | ours and the scoreboard's; nothing for what only it tells | `test_a_quarter_or_a_clock_that_was_wrong` `[P]`, `test_a_score_that_was_wrong` `[P]`, `test_a_down_and_a_ball_that_the_results_told_wrong`, `test_a_new_down_that_nothing_told_is_no_mistake` | ☑ |
| Wrong until the field | its clock 4 and 5 seconds off; one that is misread once | nothing, both times, once; what we then showed wrong | `test_a_clock_on_the_field_that_says_something_else` `[P]`, `test_a_clock_that_is_misread_once_is_no_mistake` | ☑ |
| A clock that may be off | the results of a touchdown, a field goal, good or not, and a touchback; of an extra point and other plays | it is not told, until the next play; it is | `test_knows_the_plays_whose_clock_stops_early` `[P]`, `test_knows_until_the_next_snap_that_the_clock_stopped_early` `[P]`, `test_after_a_score_or_a_touchback_the_clock_may_be_off` `[P]`, `test_a_kickoff_has_no_down_to_tell` | ☑ |
| Another part of the game | a skip, a rewind, frames that went by unseen | nothing until the next scoreboard, and then again | `test_nothing_is_wrong_in_another_part_of_the_game`, `test_a_video_that_is_skipped_through_is_no_mistake`, `test_frames_that_went_by_unseen_are_no_mistake` | ☑ |
| The time in the video | at 1x and 2x, a pause, an old picture; a skip of 1.5 seconds and of 1.6; another video, a browser that closes | as the browser told it; a skip; none | `test_goes_on_from_what_was_told_at_the_speed_of_the_video`, `test_stands_still_while_the_video_is_paused`, `test_a_position_that_does_not_follow_is_a_skip` `[P]`, `test_a_pause_and_another_speed_are_no_skips`, `test_knows_nothing_of_a_video_that_windows_does_not_list`, `test_a_browser_that_closes_ends_nothing` | ☑ |
| How a line looks | the time in the video and in the game, and each of them missing; the longest ones | `[12:33] Q2 10:28`, as far as it is known; 120 columns at most | `test_writes_when_it_was` `[P]`, `test_logs_what_went_wrong_with_the_time_in_the_video`, `test_every_line_fits_in_a_console` | ☑ |
| The game comes and goes | quit at the menu; lost and found; what the user does | `Game quit`, once; both lines; nothing | `test_logs_once_that_the_game_was_quit`, `test_the_log_says_that_the_game_is_lost_and_found`, `test_the_log_leaves_out_what_the_user_did` `[P]`, `test_the_log_leaves_out_the_shortcut_and_gameplay` | ☑ |
| Dropped frames | 8 frames that wait, and 2 more; 1 more a second later, and another 10 later | how many were not read, every 10 seconds | `test_logs_frames_that_were_not_read_now_and_then` | ☑ |

## The files that came with the scorebug

| File | What it covers | Input | Tests |
|---|---|---|---:|
| `test_app.py` | `run` and `App`: which windows get a scorebug, the shortcuts and the active window, the look that is saved, when the score bug shows, hides, fades and is covered, the notices, the game itself beside videos, its full screen and its message boxes, every line that is said and which ones are for the log only, errors in one window, the league file's records before the stadium screen's | stand-ins for the windows, the overlays, the watcher and the league; real clips | 170 |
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
| `test_sources.py`, `test_windows.py`, `test_window_events.py`, `test_capture.py` | Which windows can show a game; the season and the week in a title; what is asked of Windows about windows, screens and events; a real capture | real windows the tests open | 95 |
| `test_scoreboard.py`, `test_situation.py`, `test_tracker.py` | Reading the score, also off half-drawn scoreboards, the quarter, the time, the timeouts, the down and both clocks off real frames; keeping the last good score, and the down of a play's results | `data/frames` | 188 |
| `test_screens.py`, `test_toss.py`, `test_pause.py` | Knowing the game's other screens, at several sizes: halftime, results, menus, the referee, the report of a play, an injury, the stadium, its teams and the places of their records, the coin toss and who chose what, the pauses; a game that keeps its records | `data/frames` | 324 |
| `test_locate.py`, `test_youtube.py`, `test_game_in_video.py` | Finding the game's picture in a window and in a video, and cutting from it | `data/frames` | 103 |
| `test_clock.py`, `test_reader.py`, `test_field.py`, `test_snap.py` | Our own clocks between two score screens, the field, the snap and the kick, frame for frame; the names that show | `data/frames`, `data/clips` | 229 |
| `test_watcher.py` | The driver: from captured frames to the display, its threads and its errors | `data/frames`, a stand-in for the capture | 80 |
| `test_own_window.py` | The game's own window: known by its title and its program; where its picture is, worked out from the window; when the window is asked about again; full screen and the small screen; frames read at that place, with no search; the game's own pixels | `data/frames`, a stand-in for Windows | 28 |
| `test_chrome.py`, `test_chrome_watcher.py`, `test_chrome_app.py` | Where the video is in Chrome, by a stand-in for Chrome's answers; the driver that goes by them; all of it from the window to what shows | `data/frames`, stand-ins | 110 |

## Not covered here

- A real game and a real video: the hand-run test.
- The tools in `tools/scorebug`: their pictures are compared with the committed ones.
