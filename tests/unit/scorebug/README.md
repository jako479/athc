# scorebug — Test Matrix

Cases covered for the scorebug, `src/athc/scorebug`. Convention in [../../../docs/design/testing-unit.md](../../../docs/design/testing-unit.md).

The tests came with the scorebug, with only their imports, paths and the names of what athc replaced changed. So the files that came are listed one row each, by what they cover; the five that are new here, the messages, the template matching, what wakes the app and the teams' records from the league file and from the stadium screen, have a row per case. `[P]` = parametrized over variants. Status: ☐ planned · ☑ done. **Implemented** — `pytest tests/unit/scorebug` → 4311 passing.

The command itself, with the tool stubbed: [tests/integration/README.md](../../integration/README.md#athc-scorebug). The scorebug on real games and real videos is not tested here: [tests/ai_driven](../../ai_driven/README.md) is run by hand.

## Input

| Input | What |
|---|---|
| `data/frames/` | Real frames of the league's recordings, 616 x 480, and whole pictures of its videos on YouTube: [README](data/frames/README.md) |
| `data/clips/` | Stretches of two recordings, frame for frame, with what shows on each frame: [README](data/clips/README.md) |
| `data/names/` | Real pictures of team names from bad videos: [README](data/names/README.md) |
| `data/records/` | Real pictures of both teams' records on the stadium screen, from 144p to 1080p: [README](data/records/README.md) |
| `tests/unit/fbpro98_lge/data/` | The PNFL's real league files of 2047 and 2049 |
| `conftest.py` | The fixtures that load them; `Drawing`, a stand-in for the one window; `KnownPlaces`, a stand-in for Windows' events; `Said`, a stand-in for athc's console |
| The package's own pictures, fonts and data | `src/athc/scorebug/images`, `fonts` and `data`, as the scorebug loads them |

- Helpers are imported by their full name, as everywhere in athc: `from tests.unit.scorebug.conftest import ...`. Some test files share theirs the same way.
- Most tests draw into stand-ins. A few open real windows of their own on the desktop, or ask Windows about them: `test_sheet.py`, `test_windows.py`, `test_window_events.py`, `test_capture.py`, `test_keys.py`, `test_wake.py`. They need an unlocked PC: one of them changes the order of real windows, which Windows does not do behind its lock screen.
- The settings file, `scorebug.toml`, is never the user's own: a test names a file in its own `tmp_path`, and the `config_dir` fixture of `tests/conftest.py` gives every test a settings folder of its own.

## messages.py — what the scorebug says

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Nobody listens yet | every kind said before `connect` | nothing raises | `test_says_nothing_before_it_is_connected` | ☑ |
| Nobody listens any more | every kind said after `disconnect` | nothing heard, nothing raises | `test_says_nothing_after_it_is_disconnected` | ☑ |
| Each kind to its own listener | progress, rare progress, warn, fail, an unexpected error | each text at its callback | `test_each_kind_reaches_its_own_listener` | ☑ |
| A kind without a listener | only `progress` connected | the rest is dropped | `test_a_kind_that_nobody_listens_to_is_dropped` | ☑ |
| A listener that cannot write | every listener raises `OSError`, as with the console gone | nothing raises | `test_a_listener_that_cannot_write_stops_nobody` | ☑ |
| The window's tag | every kind inside `about_window`, one inside another | `[1, process 7] ` first; the inner tag inside; none outside | `test_a_line_says_which_window_it_is_about` | ☑ |
| A text of two lines | a warning inside `about_window` | the tag on each line | `test_every_line_of_a_text_says_which_window_it_is_about` | ☑ |
| The tag after an error | an error raised inside `about_window` | no tag afterward | `test_the_tag_is_gone_after_an_error` | ☑ |
| A tag for each thread | two threads, each in its own window | each line has its own thread's tag | `test_every_thread_has_its_own_tag` | ☑ |
| The same trouble, rarely | at 0, at 10 s less 0.01, at 10 s; another subject | said, not said, said; the other one at once | `test_says_the_same_trouble_only_now_and_then` | ☑ |
| The same trouble in two windows | one subject, two tags | once for each window | `test_the_same_trouble_is_said_for_each_window` | ☑ |
| A new start | connect, say, disconnect, twice | said both times | `test_a_new_start_says_the_same_trouble_again` | ☑ |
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
| Slow steps | 50 ms each, 100 each second | one after the other; at most one more after the stop | `test_a_slow_step_does_not_pile_up` | ☑ |
| News and timers between slow steps | 20 ms each, 1000 each second | both get their turn | `test_a_slow_step_leaves_room_for_news_and_timers` | ☑ |
| Another pace while they run | 20, then 100 each second | the new one counts, in one row | `test_running_steps_take_another_rate` | ☑ |
| Steps after a stop | run, stop, run | they come again | `test_steps_come_again_after_a_stop` | ☑ |
| News while it closes | `wake()` after the stop and after the window is gone | nothing heard, nothing raises | `test_news_while_it_closes_is_dropped` | ☑ |
| News on its way at the end | the main loop ends with both threads at work | closed within 2 seconds | `test_closes_at_once_with_news_on_its_way` | ☑ |
| Never started | `stop` alone | back at once | `test_one_that_never_started_closes_at_once` | ☑ |

## video/template_matching.py — words from the game's letters

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Which letters have a template | `St. Louis` and `Montréal` on the scoreboard; capitals and small letters of the stadium screen's city | there, not there; only capitals | `test_knows_which_letters_have_a_template` `[P]` | ☑ |
| How wide a line is | two lines of the coin toss | 130, 132 | `test_measures_a_line` | ☑ |
| No empty columns at the ends | a name with a space at both ends, every font | the first and the last column lit; from 0 to 1 | `test_a_word_has_no_empty_columns_at_its_ends` | ☑ |
| Letters further apart | a name with a spacing of 0 and of 4 | 4 wider for each letter before the last | `test_spacing_moves_each_letter_further` | ☑ |
| The empty room around a word | a word centered, and from column 3 | one page for each blur; two empty rows above and under it; the word at its columns | `test_a_word_is_laid_out_with_empty_room_around_it` | ☑ |
| A word that is too wide | wider than its page, centered and from column 3 | cut off on the right | `test_what_does_not_fit_on_the_right_is_cut_off` `[P]` | ☑ |
| A name is like itself | a name in a gray area, every font and blur | 0.95 or more | `test_a_name_is_like_itself` `[P]` | ☑ |
| A longer and a shorter name | Tampa Bay and Tampa, each shown | the one that is shown is more alike | `test_a_name_is_not_taken_for_a_longer_or_a_shorter_one` `[P]` | ☑ |
| An even area | gray 0, 100 and 255, every font | under 0.3 | `test_an_even_area_is_like_no_name` `[P]` | ☑ |
| A template and its area | as large as the area; one row and one column larger | a likeness; -1 | `test_a_template_must_fit_into_the_area` `[P]` | ☑ |

## league.py — the teams' records from the league file

Each on a copy of a real file as `PNFL.lge`, in the test's own folder.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| A title's season and week: week 1, 15, 16, 17 and 19; 20 and 0; the two teams in another week | 2047 after the Super Bowl | both records after the week before, 0-0 in week 1, the whole season's in the playoffs; None | `test_a_title_tells_the_game` `[P]` | ☑ |
| The home team first | the same | each record with its team | `test_each_record_stays_with_its_team_whoever_is_at_home` | ☑ |
| The season before and after the file's | the same, with a week and without | None | `test_another_season_has_no_records` `[P]` | ☑ |
| No title: a game to come; both games of two teams that meet twice, with one to come and with none; a game that is over, asked for either way around; round 2 after a game in the season; the final | 2049 after week 14, 2047 after round 1 and after the Super Bowl | the next game's at that place, or else the last one's there | `test_without_a_title_it_is_their_next_game_or_else_their_last` `[P]` | ☑ |
| A season without a week | 2047 after the Super Bowl | their last game's | `test_a_season_without_a_week_is_enough` | ☑ |
| Week 16 in a file after week 14, with a title and without | 2049 after week 14 | None | `test_a_file_that_is_behind_has_no_records` `[P]` | ☑ |
| Cities without nicknames, in any letters | 2047 | found | `test_a_team_is_known_by_its_city_if_it_has_no_nickname` | ☑ |
| `Visitor`, no name at all, our city with a nickname of no team here | 2047 | None, at home or away | `test_a_team_that_is_not_in_the_league_has_no_records` `[P]` | ☑ |
| Two teams of one city | 2047 with the Raiders moved to Denver | None by the city, found by the nickname | `test_a_city_of_two_teams_does_not_tell_which` | ☑ |
| `niners`, `49ers`, `49ERS` | 2047 | the 49ers | `test_a_short_nickname_is_the_team_too` `[P]` | ☑ |
| Teams of another league, two that never met, a team and itself | 2047 | None | `test_two_teams_that_do_not_meet_have_no_records` `[P]` | ☑ |
| Another file between two games | 2049 after week 14, then 15 | None, then records | `test_the_file_is_read_anew_for_each_game` | ☑ |
| No file; one cut in half; one that cannot be opened | asked twice each, inside a window's tag | None, and one `WARN <path>: <reason>` without the tag; found again once it can be opened | `test_a_missing_file_is_told_once`, `test_a_file_cut_in_half_is_told_once`, `test_a_file_that_the_game_is_writing_is_told_once` | ☑ |
| Two different troubles | no file, then an empty one | a line for each | `test_each_trouble_has_its_own_line` | ☑ |
| The settings name a league and its folder | `athc.toml`, `league.toml` | that file, and its records | `test_opens_the_file_that_the_settings_name` | ☑ |
| The command names a file | 2047, a broken `athc.toml` | that file, and its records; nothing said | `test_a_file_that_is_named_is_the_one_that_is_read` | ☑ |
| The command names a league | another one is set | the file of the one that is named | `test_a_league_that_is_named_is_the_one_that_is_read` | ☑ |
| The command names none | nothing, an empty name, a blank one | None; nothing said | `test_none_is_named` `[P]` | ☑ |
| A named league that cannot be read | no file; an empty one; no such league; one without `path`; one without a file | raises, and no warning | `test_a_named_file_or_league_must_be_there` | ☑ |
| No `athc.toml`, no league in it, a blank one | settings | `Team records: from the stadium screen, as no league is set.` | `test_no_league_is_no_trouble` `[P]` | ☑ |
| No `path`; no folder for the league; two unknown names in `league.toml`; a broken `athc.toml` | settings | None, and a `WARN` for each line as athc words it | `test_a_league_without_its_folder_is_told`, `test_a_league_that_is_not_there_is_told`, `test_every_line_of_broken_settings_is_told`, `test_a_broken_athc_toml_is_told` | ☑ |

## video/records.py — the teams' records from the stadium screen

`drawn` = a record put together from the game's digits on the photo of a real stadium screen. `likeness replaced` = the test says how alike each record is.

| Case | Input | Expected | Test | Status |
|---|---|---|---|---|
| Real records with the week, 144p to 1080p | `data/records` | both right | `test_reads_real_records_with_the_week` `[P]` | ☑ |
| The same without the week | `data/records` | both right; at 144p both right or both None | `test_reads_real_records_without_the_week` `[P]` | ☑ |
| 0-0: no week, week 0, 1 and 20; week 17 and 19 | `data/records`, a playoff game | 0-0; None | `test_0_0_is_a_record_but_not_in_the_playoffs` `[P]` | ☑ |
| Weeks 17 to 19 | `likeness` that fails | None, and nothing compared | `test_nothing_is_compared_in_the_playoffs`, `test_the_weeks_of_a_season` | ☑ |
| The stadium screens at 0.7, 1, 1.5 and 2.25 of their size, with the week and without | `data/frames` | both right | `test_reads_the_stadium_screen_at_every_size` `[P]` | ☑ |
| The stadium screens in a bad stream, with the week | `data/frames` | both right | `test_reads_the_stadium_screen_in_a_bad_stream` `[P]` | ☑ |
| A wrong week in the title | 48W12 as week 5 | 9-2 and 6-5 | `test_a_wrong_week_in_the_title_is_overruled` | ☑ |
| Only the photo | a stadium screen without its records | None | `test_places_without_a_record_read_as_nothing` | ☑ |
| Every digit at each place, 15-0, 1-11, 7-6-2 | drawn, with the week and without | read | `test_reads_every_record_that_there_can_be` `[P]` | ☑ |
| 16 games, three ties | drawn | not read as themselves | `test_a_record_that_there_cannot_be_is_not_read_as_itself` `[P]`, `test_a_season_has_up_to_15_games_before_the_last_and_two_ties` | ☑ |
| A different number of games | drawn | not read as both are | `test_records_of_a_different_number_of_games_are_no_pair` `[P]` | ☑ |
| The best record alone has another number of games than the other team's | likeness replaced | the best pair | `test_two_records_are_read_together` | ☑ |
| A pair at 0.8 and 0.799; ahead by 0.02 and 0.019, for either team | likeness replaced | read; None | `test_both_of_a_pair_must_be_alike_enough` `[P]`, `test_both_of_a_pair_must_be_ahead` `[P]` | ☑ |
| With the week, one at 0.8 and 0.799; ahead by 0.01 and 0.009 | likeness replaced | read; that one None and the other read | `test_with_the_week_each_record_must_be_alike_enough` `[P]`, `test_with_the_week_each_record_must_be_ahead` `[P]` | ☑ |
| A pair of another week, ahead by 0.03 and 0.029, for either team; one that is not sure | likeness replaced | the pair; the week's | `test_a_pair_must_be_further_ahead_to_overrule_the_week` `[P]`, `test_a_pair_that_is_not_sure_overrules_nothing` | ☑ |
| Week 16 | likeness replaced | records of 15 games | `test_in_the_last_week_a_team_has_15_games` | ☑ |

## The files that came with the scorebug

| File | What it covers | Input | Tests |
|---|---|---|---:|
| `test_app.py` | `run` and `App`: which windows get a scorebug, the shortcuts and the active window, the look that is saved, when the score bug shows, hides, fades and is covered, the notices, the game itself beside videos, its full screen and its message boxes, every line that is said, errors in one window, the league file's records before the stadium screen's | stand-ins for the windows, the overlays, the watcher and the league; real clips | 365 |
| `test_bars.py` | Every network's bar drawn: its texts, colors, timeouts, each modern logo's own size and place, play clock, kickoffs, tries, overtime, its straight edges; the teams' records, where each network has them, in what color, what lies behind them and what they stay off; the pictures and fonts that come with the program | the package's pictures | 747 |
| `test_changes.py` | How each network brings in a new down, picture by picture | the package's pictures | 195 |
| `test_bar_overlay.py` | A bar at its place in the one window, at every size and place, with its changes running | `Drawing` | 224 |
| `test_overlay.py`, `test_notice.py`, `test_letters.py` | The plain text style, the notices, and their letters; what a down and a record read as | `Drawing` | 72 |
| `test_sheet.py` | The one see-through window: what it keeps, where it lies, what it hands Windows | a real window | 89 |
| `test_settings.py` | The settings file, `scorebug.toml`: made with the usual shortcuts, the user's shortcuts, the missing ones added, those of earlier versions ignored, every mistake told at once and the file left as it is, the look kept and the rest left alone, a save that is refused | a file in the test's own folder | 27 |
| `test_look.py` | Every change of the look, its limits, and what is saved and read back | the test's settings folder | 61 |
| `test_keys.py` | Reading a shortcut; the hotkeys, asked of Windows for real | Windows | 19 |
| `test_teams.py`, `test_names.py` | Which team a city and a title stand for, its colors and pictures; the list of teams; reading every team on the scoreboard and on the stadium screen, real names at every size and in bad videos; settling on the names | `data/names`, `data/frames` | 355 |
| `test_sources.py`, `test_windows.py`, `test_window_events.py`, `test_capture.py` | Which windows can show a game; the season and the week in a title; what is asked of Windows about windows, screens and events; a real capture | real windows the tests open | 128 |
| `test_scoreboard.py`, `test_situation.py`, `test_tracker.py` | Reading the score, the quarter, the time, the timeouts, the down and both clocks off real frames; keeping the last good score | `data/frames` | 403 |
| `test_screens.py`, `test_toss.py`, `test_pause.py` | Knowing the game's other screens, at four sizes: halftime, results, menus, the referee, the report of a play, an injury, the stadium, its teams and the places of their records, the coin toss and who chose what, the pauses; a game that keeps its records | `data/frames` | 531 |
| `test_locate.py`, `test_youtube.py`, `test_game_in_video.py` | Finding the game's picture in a window and in a video | `data/frames` | 123 |
| `test_clock.py`, `test_reader.py`, `test_field.py`, `test_snap.py` | Our own clocks between two score screens, the field, the snap and the kick, frame for frame; the names that show | `data/frames`, `data/clips` | 398 |
| `test_watcher.py` | The driver: from captured frames to the display, its threads and its errors | `data/frames`, a stand-in for the capture | 101 |
| `test_own_window.py` | The game's own window: known by its title and its program; where its picture is, worked out from the window; when the window is asked about; full screen and the small screen; frames read at that place, with no search; the game's own pixels | `data/frames`, a stand-in for Windows | 41 |
| `test_chrome.py`, `test_chrome_watcher.py`, `test_chrome_app.py` | Where the video is in Chrome, by a stand-in for Chrome's answers; the driver that goes by them; all of it from the window to what shows | `data/frames`, stand-ins | 168 |

## Not covered here

- A real game and a real video: the hand-run test.
- The tools in `tools/scorebug`: their pictures are compared with the committed ones.
