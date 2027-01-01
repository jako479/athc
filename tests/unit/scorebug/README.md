# scorebug — Test Matrix

Cases covered for the scorebug, `src/athc/scorebug`. Convention in [../../../docs/design/testing-unit.md](../../../docs/design/testing-unit.md).

The tests came with the scorebug, with only their imports, paths and the names of what athc replaced changed. So the files that came are listed one row each, by what they cover; the three that are new here, the messages, the template matching and what wakes the app, have a row per case. `[P]` = parametrized over variants. Status: ☐ planned · ☑ done. **Implemented** — `pytest tests/unit/scorebug` → 4051 passing.

The command itself, with the tool stubbed: [tests/integration/README.md](../../integration/README.md#athc-scorebug). The scorebug on real games and real videos is not tested here: [tests/ai_driven](../../ai_driven/README.md) is run by hand.

## Input

| Input | What |
|---|---|
| `data/frames/` | Real frames of the league's recordings, 616 x 480, and whole pictures of its videos on YouTube: [README](data/frames/README.md) |
| `data/clips/` | Stretches of two recordings, frame for frame, with what shows on each frame: [README](data/clips/README.md) |
| `data/names/` | Real pictures of team names from bad videos: [README](data/names/README.md) |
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

## The files that came with the scorebug

| File | What it covers | Input | Tests |
|---|---|---|---:|
| `test_app.py` | `run` and `App`: which windows get a scorebug, the shortcuts and the active window, the look that is saved, when the score bug shows, hides, fades and is covered, the notices, the game itself beside videos, its full screen and its message boxes, every line that is said, errors in one window | stand-ins for the windows, the overlays and the watcher; real clips | 347 |
| `test_bars.py` | Every network's bar drawn: its texts, colors, timeouts, each modern logo's own size and place, play clock, kickoffs, tries, overtime, its straight edges; the teams' records, where each network has them, in what color, what lies behind them and what they stay off; the pictures and fonts that come with the program | the package's pictures | 747 |
| `test_changes.py` | How each network brings in a new down, picture by picture | the package's pictures | 195 |
| `test_bar_overlay.py` | A bar at its place in the one window, at every size and place, with its changes running | `Drawing` | 224 |
| `test_overlay.py`, `test_notice.py`, `test_letters.py` | The plain text style, the notices, and their letters | `Drawing` | 69 |
| `test_sheet.py` | The one see-through window: what it keeps, where it lies, what it hands Windows | a real window | 89 |
| `test_settings.py` | The settings file, `scorebug.toml`: made with the usual shortcuts, the user's shortcuts, the missing ones added, those of earlier versions ignored, every mistake told at once and the file left as it is, the look kept and the rest left alone, a save that is refused | a file in the test's own folder | 27 |
| `test_look.py` | Every change of the look, its limits, and what is saved and read back | the test's settings folder | 61 |
| `test_keys.py` | Reading a shortcut; the hotkeys, asked of Windows for real | Windows | 19 |
| `test_teams.py`, `test_names.py` | Which team a city and a title stand for, its colors and pictures; the list of teams; reading every team on the scoreboard and on the stadium screen, real names at every size and in bad videos; settling on the names | `data/names`, `data/frames` | 355 |
| `test_sources.py`, `test_windows.py`, `test_window_events.py`, `test_capture.py` | Which windows can show a game; what is asked of Windows about windows, screens and events; a real capture | real windows the tests open | 118 |
| `test_scoreboard.py`, `test_situation.py`, `test_tracker.py` | Reading the score, the quarter, the time, the timeouts, the down and both clocks off real frames; keeping the last good score | `data/frames` | 403 |
| `test_screens.py`, `test_toss.py`, `test_pause.py` | Knowing the game's other screens, at four sizes: halftime, results, menus, the referee, the report of a play, an injury, the stadium and its teams, the coin toss and who chose what, the pauses | `data/frames` | 503 |
| `test_locate.py`, `test_youtube.py`, `test_game_in_video.py` | Finding the game's picture in a window and in a video | `data/frames` | 123 |
| `test_clock.py`, `test_reader.py`, `test_field.py`, `test_snap.py` | Our own clocks between two score screens, the field, the snap and the kick, frame for frame; the names that show | `data/frames`, `data/clips` | 398 |
| `test_watcher.py` | The driver: from captured frames to the display, its threads and its errors | `data/frames`, a stand-in for the capture | 96 |
| `test_own_window.py` | The game's own window: known by its title and its program; where its picture is, worked out from the window; when the window is asked about; full screen and the small screen; frames read at that place, with no search; the game's own pixels | `data/frames`, a stand-in for Windows | 41 |
| `test_chrome.py`, `test_chrome_watcher.py`, `test_chrome_app.py` | Where the video is in Chrome, by a stand-in for Chrome's answers; the driver that goes by them; all of it from the window to what shows | `data/frames`, stand-ins | 166 |

## Not covered here

- A real game and a real video: the hand-run test.
- The tools in `tools/scorebug`: their pictures are compared with the committed ones.
