# Scorebug Events and Timers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the scorebug's 15 ms loop: everything runs at an event, at the moment it is due, or in one of two slow checks.

**Architecture:** The sources of news (Windows' events, the frames, Chrome, the shortcuts) call a `wake` that never blocks. One new module brings it to the main thread, where the same `Scorebug.update` as today looks and draws. Each update says when the next change is due, and that is one Tk timer. Fades and animations have a step of their own that only draws, at the monitor's speed.

**Tech Stack:** Python 3.13, Tk, ctypes on the Windows API, pytest.

**Spec:** `docs/superpowers/specs/2026-12-31-scorebug-events-and-timers-design.md`

## Global Constraints

- The backup runs every half second, the check for covering windows every 100 ms and only while there is a game. Nothing runs every 15 ms.
- A fade still takes 0.25 seconds (`FADE_FOR`); the animations of a new down keep their times.
- Without an answer from Windows the monitor's speed is 60.
- What a frame tells, and how it is read, does not change.
- `wake` may be called on any thread, also with a lock held. It never blocks and never calls Tk.
- Only the main thread touches a `Scorebug`, an overlay or the sheet.
- AGENTS.md holds: type hints, 88 columns, comments say why, CRLF with a final newline in every text file.
- Commits: one short line, `scorebug: ...`, with no trailers and no mention of any AI tool.
- Tests: only those of the code just changed while working, with `uv run pytest --no-cov <files>`. Never all of them. A test that pins what the spec changes is changed with it; any other expected value stays.

## Review Focus

- The title goes A, B, A within moments: what shows is the game of A, never B's. (Task 4)
- Only the count of notifications in the title changes, as from `(3) Game - YouTube` to `(4) Game - YouTube`: nothing hides and nothing starts over. (Task 4)
- Two games on the screen, and one changes its video: the other one's score bug and animation go on. (Task 5)
- A window closes in the middle of an animation: the steps end, with no error. (Task 5)
- News comes while the scorebug is being closed: it ends at once, with no error and no wait. (Task 1)

---

### Task 1: Waking the main thread, and the monitor's speed

**Files:**
- Create: `src/athc/scorebug/wake.py`
- Modify: `src/athc/scorebug/windows.py` (beside `get_screen`)
- Test: `tests/unit/scorebug/test_wake.py`, `tests/unit/scorebug/test_windows.py`

**Interfaces:**
- Produces, in `wake.py`:

```python
class Wakeups:
    def __init__(
        self,
        root: tk.Misc,
        on_news: Callable[[], None],
        on_step: Callable[[], None],
    ) -> None: ...
    def start(self) -> None: ...
    def stop(self) -> None: ...
    def wake(self) -> None: ...
    def run_steps(self, rate: int) -> None: ...
    def stop_steps(self) -> None: ...
```

- Produces, in `windows.py`: `USUAL_RATE = 60` and `get_refresh_rate(x: int, y: int) -> int`

- [ ] **Step 1: Write the failing tests of `Wakeups`,** with a real hidden Tk root whose main loop runs for the test (`open_root` in `app.py` shows how one is made):
  - `test_news_arrives_on_the_main_thread`: `wake()` from another thread calls `on_news` once, on the main thread.
  - `test_many_wakes_at_once_are_one`: 100 calls of `wake()` while the main loop is busy for 50 ms call `on_news` once or twice, not more.
  - `test_wake_never_waits`: with the main loop busy for 300 ms, `wake()` is back within 50 ms.
  - `test_steps_come_at_the_rate_until_they_are_stopped`: `run_steps(100)` for 0.5 seconds calls `on_step` 35 to 51 times; after `stop_steps()` at most one more comes.
  - `test_a_slow_step_does_not_pile_up`: with an `on_step` of 50 ms and `run_steps(100)`, no more than one step comes after `stop_steps()`.
  - `test_running_steps_take_another_rate`: a second `run_steps` with another rate counts from then on, and does not start a second row of steps.
  - `test_news_while_it_closes_is_dropped`: `wake()` before `start()`, after `stop()` and after the root is destroyed raises nothing, and `stop()` is back within 2 seconds.
- [ ] **Step 2: Run them,** `uv run pytest --no-cov tests/unit/scorebug/test_wake.py`. Expected: FAIL, no module `wake`.
- [ ] **Step 3: Write `wake.py`.** `wake()` only sets a `threading.Event`. A daemon thread waits for it and hands the news to Tk with `event_generate(..., when="tail")`, which may block that thread and no other. A second daemon thread paces the steps with `time.sleep(1 / rate)`, as Tk's own timers and `Event.wait` only go in steps of about 15 ms on Windows. It sends no step while the last one is not done. Both end quietly on `RuntimeError` and `tk.TclError`, which Tk raises while it ends.
- [ ] **Step 4: Run them.** Expected: PASS.
- [ ] **Step 5: Write the failing tests of `get_refresh_rate`,** with Windows' answer replaced: 144 gives 144; 2 gives 2; 1 and 0, which mean "the usual one" to Windows, give 60; no answer gives 60. And one against the real desktop: at the point (0, 0) it is at least 2.
- [ ] **Step 6: Write it:** `MonitorFromPoint`, then `GetMonitorInfoW` with a `MONITORINFOEXW` for the device's name, then `EnumDisplaySettingsW` with `ENUM_CURRENT_SETTINGS` (-1), and `dmDisplayFrequency` of it.
- [ ] **Step 7: Run both test files.** Expected: PASS.
- [ ] **Step 8: Commit:** `scorebug: wake the main thread from others; the monitor's speed`

### Task 2: When the clocks change next

**Files:**
- Modify: `src/athc/scorebug/video/clock.py` (`RunningClock`), `src/athc/scorebug/video/reader.py` (`GameReader`)
- Test: `tests/unit/scorebug/test_clock.py`, `tests/unit/scorebug/test_reader.py`

**Interfaces:**
- Produces: `RunningClock.next_change(now: float, game_left: int | None) -> float | None`, a moment in the game's time
- Produces: `GameReader.next_change() -> float | None`, in seconds from now; None if nothing is due, also while the game is paused
- `RunningClock.see_field` gets one more keyword, `moves_until: float | None = None`: until when the picture counts as moving if no frame follows. `GameReader._read_field` passes `self._moved_at + PAUSED_AFTER`.

During a play `gone()` only grows with a frame today. Now it goes on between two frames, up to `moves_until`, and by `LONGEST_STEP` at most:

```python
def _ahead(self, now: float) -> float:
    """The play's time since the last frame, as far as the picture counts as moving."""
    if not self._is_counting:
        return 0.0
    return min(max(min(now, self._moves_until) - self._counted_to, 0.0), LONGEST_STEP)
```

A frame that tells of a moving picture adds `min(now - counted_to, LONGEST_STEP)`, as today. One that tells of a still picture adds `_ahead(now)`, and so does `open_scoreboard`, so that our clock never goes back.

- [ ] **Step 1: Write the failing tests in `test_clock.py`:**
  - `test_a_play_counts_on_between_two_frames`: snap, a moving frame at t with `moves_until` t + 0.5; `gone` at t + 0.4 has grown by what 0.4 seconds are worth.
  - `test_a_play_stands_still_once_the_picture_does`: with no more frames, `gone` at t + 0.5 and at t + 5 is the same.
  - `test_a_still_frame_takes_nothing_back` and `test_a_score_screen_takes_nothing_back`: `gone` right before and right after is the same.
  - `test_next_change_is_when_the_clocks_change`, over these states: a running game clock before the snap, the play clock alone, both, a play, the play clock's 40 that comes after the snap (`FULL_AFTER`), and a missed score screen (`MISSED_AFTER`). For each: all the numbers are the same 1 ms before `next_change` and at least one is another 1 ms after it. Also at a pace of 0.35 and 1.4.
  - `test_nothing_is_due`: clocks that stand still, a play clock at 0, a game clock at 0:00, a play whose next second comes after `moves_until`. Each gives None. A play whose next second comes right at `moves_until` is due.
- [ ] **Step 2: Run** `uv run pytest --no-cov tests/unit/scorebug/test_clock.py`. Expected: the new ones FAIL.
- [ ] **Step 3: Write `next_change`** as the earliest of each clock's own next change. Leave `A_HAIR` in, so that at the returned moment the number has changed.
- [ ] **Step 4: Write `GameReader.next_change` with its tests in `test_reader.py`:** None while `game_time.is_held`; the same moment again, less the time that passed, after a pause; None before the first score.
- [ ] **Step 5: Run both files.** Expected: PASS, the tests from before with their values as they are.
- [ ] **Step 6: Commit:** `scorebug: the clocks tell when they change next`

### Task 3: Everything that brings news says so

**Files:**
- Modify: `src/athc/scorebug/window_events.py`, `src/athc/scorebug/video/watcher.py`, `src/athc/scorebug/video/chrome.py`, `src/athc/scorebug/video/own_window.py`, `src/athc/scorebug/keys.py`
- Test: the test file of each

**Interfaces:**
- Each of them gets a public attribute `on_news: Callable[[], None]`, which does nothing until the app sets it: `WindowEvents`, `Watcher`, `ChromeVideos`, `Shortcuts`. It is called with no lock held.
- Produces: `WindowEvents.take_renamed() -> set[int]`, the followed windows with a new title since the last call
- Produces: `Watcher.next_change() -> float | None`, in seconds: the earlier of the game's and, while the picture is missing, the end of `LOST_AFTER`

- [ ] **Step 1: Write the failing tests, then the code, for `WindowEvents`.** `EVENTS` starts at `EVENT_OBJECT_DESTROY` and now ends at `EVENT_OBJECT_NAMECHANGE` (0x800C).
  - A new name of a followed window itself puts it into `take_renamed()`, which is empty at the next call, and calls `on_news`. It does not ask for the window's place.
  - A new name of anything in the window (another `thing` or `child`), or of a window that is not followed, does neither.
  - An event after which the place is another one, or none, calls `on_news`. One after which it is the same does not.
- [ ] **Step 2: The same for `Watcher`.** After each frame in `_on_frame`, and after each round of the search, it compares what the app would see with what it saw last: `picture`, `lost`, `cover`, `may_be_old`, `after_snap`, `report_up`, `injury_up`, `display`, and the moment of `next_change`. It calls `on_news` if any of them is another one. A moment less than 10 ms off is the same; None and a moment never are.
  - Two frames with nothing new call it no second time. A new score, a snap, a scoreboard, a picture that is found or gone, and a clock that is set anew each call it once.
  - 10 ms off is news, 9 ms off is none.
- [ ] **Step 3: The same for `ChromeVideos`:** an answer that differs from the last one calls it, also where only `is_still` or `has_strip` differs, which `==` leaves out. The same answer does not, and neither does another `asked_at`.
- [ ] **Step 4: The same for `Shortcuts`:** a pressed shortcut is in the queue before `on_news` is called.
- [ ] **Step 5: The half second:** `ASK_EVERY = 0.5` in `chrome.py`, and its message ends in `Retrying in half a second.` In `own_window.py`, `WINDOW_EVERY` goes: `look_at_window(always: bool = False)` asks if the window is at another place, and always if told so, which the backup does.
- [ ] **Step 6: Run the test files of the five modules.** Expected: PASS.
- [ ] **Step 7: Commit:** `scorebug: windows, frames, Chrome and shortcuts tell their news`

### Task 4: One score bug: its title, its steps and what is due

**Files:**
- Modify: `src/athc/scorebug/scorebug.py`, `src/athc/scorebug/bar_overlay.py`, `src/athc/scorebug/overlay.py`
- Test: `tests/unit/scorebug/test_app.py`, `tests/unit/scorebug/test_bar_overlay.py`, `tests/unit/scorebug/test_overlay.py`

**Interfaces:**
- Consumes: `Watcher.next_change()`, `windows.get_refresh_rate(x, y)`
- Produces, on `Scorebug`:

```python
def read_title(self) -> None: ...
def update(self, now: float, is_backup: bool = False) -> None: ...
def step(self) -> None: ...
def look_over(self) -> bool: ...
def next_change(self, now: float) -> float | None: ...
@property
def is_animating(self) -> bool: ...
@property
def refresh_rate(self) -> int: ...
```

- Produces, on both overlays: `is_changing: bool`, whether an animation runs; always False for the plain text

- [ ] **Step 1: Write the failing tests of the title, then the code.** `read_title` is the only place that reads it, `watch` included; `update` goes by what it read.
  - Another video: the score bug, its notice and its animation are gone at once, with `FADE_FOR` as it is for the user, on the picture and beside it. The new video has a new game.
  - Another tab: gone at once too. Back on the same video it fades in, with the same game.
  - A video from before: its game goes on.
  - The two title lines of Review Focus.
  - In `test_fades_away_as_it_was_and_back` the case `tab` moves to a test that expects it gone at once. Minimized, covered and all the others still fade.
- [ ] **Step 2: `step`:** draws what was drawn last, `self.last`, as far as the fade and the animation are by now, and paints. It asks Windows for nothing and reads neither the title nor the watcher.
  - In the middle of a fade a step gives the same opacity as an update at that time.
  - `is_animating` is true from the start of a fade or of a new down's animation up to its end, and false after it. Test the last moment before the end and the first after it.
  - With the video paused in the middle of an animation, the steps still bring it to its end.
- [ ] **Step 3: `look_over`:** asks again only what the last update asked about other windows: whether one covers the score bug, or the place where it would be, and for the game's own window whether it is in front. True if either answer is another one. While the score bug shows, it also calls `windows.keep_above`. It draws nothing.
- [ ] **Step 4: `next_change`,** in seconds from `now`, is the earliest of: the watcher's; the end of a notice; the next turn of the league's name and the week, only while a score shows; the distance after a third down alone. None if there is none. Test each one alone, with the text the same 1 ms before it and another one right at it.
- [ ] **Step 5: `refresh_rate`:** of the monitor with the middle of the score bug.
- [ ] **Step 6: Run the three test files.** Expected: PASS.
- [ ] **Step 7: Commit:** `scorebug: gone at once at a new video; steps that only draw`

### Task 5: The app without its loop

**Files:**
- Modify: `src/athc/scorebug/app.py`
- Test: `tests/unit/scorebug/test_app.py`, `tests/unit/scorebug/test_chrome_app.py`

**Interfaces:**
- Consumes: all of the above
- Replaces `_tick`, `FOLLOW_EVERY` and `look_at` with these, all on the main thread:

| Method | When | What it does |
| :--- | :--- | :--- |
| `_on_news()` | `Wakeups.on_news`, and the timer of the next change | The shortcuts, the titles of `take_renamed()`, windows that are gone, then `update` of each score bug |
| `_back_up()` | Every `LOOK_EVERY = 500` ms, also with no window | `_follow()`, then plans itself anew |
| `_look_over()` | Every `COVER_EVERY = 100` ms, only while a score bug has a game | `look_over` of each, and `update` of those that say True |
| `_on_step()` | `Wakeups.on_step` | `step` of each that is animating; after the last one, `stop_steps` and one `update` |
| `_plan()` | After every one of these | Cancels the timer of the next change and sets one for the earliest; starts the steps, or the 100 ms check, if they are needed and do not run |

- `_follow() -> bool` stays as the whole look: `_look_around`, every title, `update(now, is_backup=True)` of each.

- [ ] **Step 1: Write the failing tests, then the code.** Most of today's tests call `_follow` and stay as they are; those of `_tick` and its delays change with it.
  - The timer of the next change is set for the earliest of all score bugs, rounded up to whole milliseconds. It is canceled and set anew at the next news. With nothing due there is none.
  - Paused in Chrome, no timer is left; played on, there is one again.
  - Another video cancels the timer of the last one.
  - Steps run at the highest `refresh_rate` of the score bugs that are animating, asked at the start of each animation, and stop after the last one.
  - The 100 ms check runs with a game, and stops without one.
  - The two window lines of Review Focus.
- [ ] **Step 2: Errors:** each of the four methods goes through `_try` for each window, so that one window's error leaves the others. An error is told once, and ends in `Retrying in half a second.` After an error in a step that window gets no more steps until its next update.
- [ ] **Step 3: `run`:** set every `on_news` to `Wakeups.wake`, a new `Watcher`'s as well before it starts; start the wakeups first; at the end stop them before the windows close.
- [ ] **Step 4: Run** `uv run pytest --no-cov tests/unit/scorebug/test_app.py tests/unit/scorebug/test_chrome_app.py`. Expected: PASS.
- [ ] **Step 5: Search** `src/athc/scorebug` for `FOLLOW_EVERY`, `_tick`, `look_at\b`, `15 ms`, `1 second` and `once a second`. Nothing of the old loop is left, in comments either.
- [ ] **Step 6: Commit:** `scorebug: events and timers in place of the 15 ms loop`

### Task 6: Measure, and the docs

**Files:**
- Modify: `docs/design/scorebug.md`, `STATUS.md`, `WORKLOG.md`

- [ ] **Step 1: Measure** with a script in the scratchpad, not in the project: how long one step takes, `overlay.show` and `sheet.paint` together, for a fade and for a new down's animation, in each style, at the game's own size and as large as in full screen on this PC's monitor. Report the median and the slowest, beside the 6.9 ms that a step has at 144 Hz. Change nothing for speed: a step that is too slow is reported.
- [ ] **Step 2: `docs/design/scorebug.md`,** read from start to end: the loop, `Following a window`, the title, a new video, the fades, the clocks during a play, Chrome's half second, the list of files with `wake.py`, the threads, the limits, and the measured times. Each "once a second" that is now every half second.
- [ ] **Step 3: `STATUS.md` and `WORKLOG.md`,** a new entry at the top of its section. `CHANGELOG.txt` stays: the command itself is still unreleased there.
- [ ] **Step 4: CRLF** in every file that was touched, checked by counting bytes.
- [ ] **Step 5: Commit:** `scorebug: docs for events and timers`
