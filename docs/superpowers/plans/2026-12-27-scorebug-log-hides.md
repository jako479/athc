# The log says why the score went away: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The log says when and why the score hides for a reason outside the game, when it is back, and what happened at the start and the end.

**Architecture:** Each `Scorebug` remembers the reason that the log has for its score being hidden, and logs only a change of it. `windows` names the window that lies over the score. `app.main` logs the start as administrator, a refused second start and a closed terminal.

**Tech stack:** Python 3.13, tkinter, ctypes, pytest, ruff, pyright.

**Spec:** `docs/superpowers/specs/2026-12-27-scorebug-log-hides-design.md`

## Global constraints

- The log lines are exactly those of the spec's table.
- When the score hides and shows does not change.
- Gameplay, the game's own screens, halftime and menus never get a line.
- All text files: UTF-8, CRLF, final newline.
- Commit messages: one short line of about 60 characters, no trailers, no mention of any AI tool.
- Never run all tests, and nothing as a baseline. Task 2 runs all affected tests, ruff and pyright once, after its last edit.
- Expected values in existing tests are authoritative. Only `test_a_second_one_does_not_start` may expect something else than now, and only what Task 2 says. If any other one fails, the code is wrong: stop and report.

## Review focus

1. A window that stays in front: one line, not one at every look. (Task 1)
2. A window that comes in front during a play, while the score is hidden anyway: no line until the score would be back. (Task 1)
3. An app whose name Windows does not tell: `another window`. (Task 1)
4. A game's window that closes while the score is hidden: `Closed.` and no `Shown again.` (Task 1)
5. A second start whose log cannot be opened: still `FAIL` in the terminal and exit code 2. (Task 2)

---

### Task 1: Why the score hides, and that it is back

**Files:** modify `src/athc/scorebug/windows.py`, `src/athc/scorebug/scorebug.py`, `docs/design/scorebug.md`; test `tests/unit/scorebug/test_windows.py`, `tests/unit/scorebug/test_app.py`

**Produces:**
- `windows.find_window_over(handle: int, area: Rect, is_beside: bool) -> int`: the window over one of the area's five points, 0 if there is none. With `is_beside` false it looks where `is_clear` does, else where `is_free` does, so there a window behind ours does not count. `is_clear` and `is_free` share this code and answer as before.
- `windows.is_cloaked(handle: int) -> bool`: `_is_cloaked` under a public name.

**In `scorebug.py`:** the reasons are constants with the spec's words. `Scorebug.why_hidden: str` is the reason that the log has, `""` while the score shows. One method logs `Hidden: <reason>.` and one logs `Shown again.`, both only on a change.

| Where | Reason |
| :--- | :--- |
| `update`: no `rect`, and the window is still open | `its window is minimized` |
| `update`: no `video` | `its window shows something else` |
| `update`: another `video` than the watcher's, before the watcher gets it | `its window shows something else` |
| `update`: no `source` | `its window cannot be captured` |
| `_show`: `look.hidden` | `its shortcut was pressed` |
| `_show`: no `picture`, or `lost` | `the game's picture is not found` |
| `_show`: not clear, and cloaked | `its window is on another desktop` |
| `_show`: not clear | `<program> is in front`, or `another window is in front` |

- The first row that fits counts.
- No line unless `reported` is about the video that the window has now. Only the row for another video looks at the one before.
- The two "not clear" rows count only if the score would show, so not for a notice alone.
- The program is asked for only when the score starts to be covered. Another one in front later is no change.
- `watch` logs `The game runs as administrator.` where it makes the `LiveGame`, if `live.process.runs_as_administrator` says True for the window's process.

- [x] **Step 1: Write the failing tests** in `tests/unit/scorebug/test_windows.py`:
  - `test_finds_the_window_over_the_score`, with `screen`: 0 with nothing on top; `OTHER` with it on each of the five points; 0 right beside a corner.
  - `test_finds_the_window_over_a_score_beside_the_picture`, with `stack`: 0 over the bare desktop and with `OTHER` behind ours; `OTHER` with it in front.
- [x] **Step 2: Write the failing tests** in `tests/unit/scorebug/test_app.py`. The `desktop` fixture gets `over = 5`, `programs = {5: "chrome.exe"}` and `cloaked = False`, with stand-ins for `find_window_over` and `is_cloaked`; `live_desktop` gets one for `scorebug.runs_as_administrator` that says False. `about_hiding(log)` returns the lines with `Hidden:` or `Shown`, without level and tag.
  - `test_the_log_says_why_the_score_hides`, with one case for each: after two looks exactly that one line, and after the change is undone and two more looks `Shown again.` behind it.

    | Change | Line |
    | :--- | :--- |
    | `title="Mail"` | `Hidden: its window shows something else.` |
    | `rect=None` | `Hidden: its window is minimized.` |
    | `uncovered=False` | `Hidden: chrome.exe is in front.` |
    | `uncovered=False, over=0` | `Hidden: another window is in front.` |
    | `uncovered=False, programs={}` | `Hidden: another window is in front.` |
    | `uncovered=False, cloaked=True` | `Hidden: its window is on another desktop.` |

  - `test_the_log_says_that_the_picture_is_gone`: the same for the watcher's `lost = True` and for `picture = None`: `Hidden: the game's picture is not found.`
  - `test_the_log_says_that_the_shortcut_hid_the_score`: `NEXT_STYLE` until `look.hidden`, then once more: `Hidden: its shortcut was pressed.`, `Shown again.`
  - `test_the_log_says_that_the_capture_is_gone`: `update` of a scorebug whose `watcher` is None: `Hidden: its window cannot be captured.`
  - `test_the_log_leaves_out_gameplay`, one case each for `after_snap` with `look.hide_at_snap`, `in_the_way`, `on_break` with `may_be_old`, and `display = None`: no line, neither when it hides nor when it is back.
  - `test_the_log_waits_for_the_end_of_a_play`: covered during a play: no line. The play ends: `Hidden: chrome.exe is in front.` Another play comes and ends: nothing new. Uncovered: `Shown again.`
  - `test_the_log_names_only_the_first_app_in_front`: `over` changes to another program while covered: still one line.
  - `test_the_log_has_each_reason_in_a_row`: covered, then minimized, then back: two `Hidden` lines and one `Shown again.`
  - `test_the_log_does_not_say_that_a_notice_is_covered`: hidden during a play, `TRANSPARENCY` pressed, covered: no line.
  - `test_the_log_says_nothing_without_a_score`: a window that never had a `display`: no line for any change of the first table.
  - `test_the_log_tells_of_another_video`: title `Other - YouTube`, whose watcher has no `display`: `Hidden: its window shows something else.` Minimized and back: nothing new. With a score: `Shown again.`
  - `test_a_window_that_closes_while_hidden_only_closes`: covered, then closed: the last line about it is `Closed.` An `update` with `rect=None` and the window not open logs nothing.
  - `test_the_log_says_which_score_hides`: `two_windows`, the second covered: only `[2, process 35988]` has a `Hidden` line.
  - `test_the_log_says_that_the_game_runs_as_administrator`, for True, False and None: the line once for True, also after the capture broke off and came back; else never.
- [x] **Step 3: Run them.** `uv run pytest --no-cov tests/unit/scorebug/test_windows.py tests/unit/scorebug/test_app.py -k "finds_the_window_over or the_log or while_hidden_only_closes"`. Expected: the new ones fail.
- [x] **Step 4: Implement** as above.
- [x] **Step 5: Run the same command.** Expected: all pass.
- [x] **Step 6: Docs.** `docs/design/scorebug.md`: the log says so if the game runs as administrator.
- [x] **Step 7: Commit:** `scorebug: the log says why the score hides`

### Task 2: The start, a second start and a closed terminal

**Files:** modify `src/athc/scorebug/app.py`, `src/athc/scorebug/windows.py`, `docs/design/scorebug.md`, `docs/usage/scorebug.txt`, `README.md`; test `tests/unit/scorebug/test_app.py`, `tests/unit/scorebug/test_windows.py`

**Produces:** `windows.on_terminal_closed(do: Callable[[], None]) -> None`: calls `do` when Windows sends `CTRL_CLOSE_EVENT` (2), through `SetConsoleCtrlHandler`. The handler always returns False, so that Windows and Python go on as before. It is kept in a module variable, or Python would free it.

**In `app.main`:**
- `Started as administrator.` in place of `Started.` if `runs_as_administrator(os.getpid())` says True.
- After the log is open: `on_terminal_closed` with `Its terminal was closed.`
- If the name is taken: open the log, then `console.fail` as now, which also logs, and close the log. A log that cannot be opened is no reason to say anything else.

- [x] **Step 1: Write the failing tests.** `desktop` and `main_only` get stand-ins: `app.runs_as_administrator` says False, and `windows.on_terminal_closed` does nothing.
  - `test_the_log_says_if_it_started_as_administrator`: True gives `Started as administrator.`; False and None give `Started.`
  - `test_a_second_one_does_not_start`: its last assertion becomes: the log is what it was before, with one more line that ends with ` ERROR The scorebug is already running.` The comment above it goes.
  - `test_a_second_one_does_not_need_the_log`: the log's place is a folder: the only line in the terminal is `FAIL The scorebug is already running.`, and the exit code is 2.
  - `test_the_log_says_that_the_terminal_was_closed`: calling what `main` gave to `on_terminal_closed` while it runs logs `Its terminal was closed.`
  - In `tests/unit/scorebug/test_windows.py`, `test_only_a_closed_terminal_counts`, with a stand-in for `SetConsoleCtrlHandler`: event 2 calls `do` once; events 0, 1, 3, 5 and 6 do not; the handler returns False each time.
- [x] **Step 2: Run them.** `uv run pytest --no-cov tests/unit/scorebug/test_windows.py tests/unit/scorebug/test_app.py -k "started_as_administrator or second_one or terminal"`. Expected: they fail.
- [x] **Step 3: Implement** as above, and run the same command. Expected: all pass.
- [x] **Step 4: Try the closed terminal once for real,** with a throwaway script in the scratchpad and never the user's own settings folder: a hidden new console that calls `start_log` and `on_terminal_closed`, then gets `WM_CLOSE`. Expected: `Its terminal was closed.` in that log. Report what came out.
- [x] **Step 5: Docs.**
  - `docs/design/scorebug.md`, "What can go wrong": the second start is in the log too; below the example, a table of the new lines, and that gameplay gets none.
  - `README.md` and `docs/usage/scorebug.txt`, where they say what the log has: also when and why the score hid other than for gameplay, and if it ran as administrator.
- [x] **Step 6: Run once, after the last edit,** one command at a time: `uv run pytest --no-cov tests/unit/scorebug/test_app.py tests/unit/scorebug/test_windows.py tests/unit/scorebug/test_bar_overlay.py`, `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`. Expected: no failure.
- [x] **Step 7: Commit:** `scorebug: the log says how it started and ended`
