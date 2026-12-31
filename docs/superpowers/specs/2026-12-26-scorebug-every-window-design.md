# A scorebug on every window with a game

## What and why

- Today one scorebug moves to the window used last. With a live game and a video open, or
  two videos, only one of them shows a score.
- From now on every window with a game has a scorebug of its own, all at the same time.
- The scorebug is still started once and is still one process.

## What was decided

- **Shortcuts** change only the scorebug of the active window. If no window with a scorebug
  is active, they do nothing.
- **Look:** each scorebug has its own style, size, place and other choices. A new one starts
  with the look that was changed last, in any window. That is also the one in the settings
  file, which stays as it is.
- **Log:** every line about a window has the window's number and its process ID:

  ```text
  2026-12-26 20:01:09 INFO [1, process 35988] Watching: 49W16 Cardinals@Packers
  2026-12-26 20:01:09 INFO [1, process 35988] Score: Chicago 14, Green Bay 13
  2026-12-26 20:01:15 INFO [2, process 40112] Watching: Front Page Sports Football Pro '98
  2026-12-26 20:01:15 INFO [2, process 40112] Score: Baltimore 6, Pittsburgh 3
  ```

  The process ID alone is not enough: two windows of one browser have the same one.
- **Covered** means that another window lies on one of the four corners of the rectangle
  around the whole scorebug, or on its middle. Then the whole scorebug hides. Today only
  the middle counts. The rectangle also takes in what stands out, as on FOX.
- **Another window that becomes active** hides nothing, as long as it covers nothing.
- **A second start** prints `FAIL The scorebug is already running.` and ends with exit code
  2, as athc does for what it could not do. The first one goes on. It is known by a name
  held in Windows, not by a file, which would be left behind after a crash.
- **The size and position** are the same for every style. Sizes go from 0 to 200, where a
  bar is as wide as the game.
- **The game in full screen** is always on top too, and a click puts it above the scorebug.
  So the scorebug puts itself back above its own window whenever that happens.

## How it behaves

- No click is needed. A scorebug shows up once there is a score to show, as today.
- Every window with a game is read all the time, also behind other windows. A minimized
  window, or one with another tab in front, rests as today.
- A scorebug hides by itself while its own window is minimized, covered or on another tab.
  The others stay.
- When a window closes, its scorebug goes away and the others go on. The game is still
  remembered for when its video is back.
- Another video in the same window keeps the window's look.
- Messages over the game, such as why a live game cannot be read, show in their own window.

## Calls made here, to check

- **Active** means that very window. Today any window of the same program counts, which
  would mix up two windows of one browser. Only the game itself keeps that rule, for its
  message boxes.
- **A window without a game found in it** has no scorebug, so shortcuts do nothing there.
  One that was hidden with Ctrl+Alt+S still counts, or it could not be brought back.
- **A corner outside the video's window or off the screen** is not covered. The widest
  bars reach a little past the game's window, and would never show otherwise.
- **A message without a score** goes by the middle of the scorebug's place, as today.
- **Hidden is not passed on:** a new scorebug always shows.
- **The keys stay taken** from other programs while the scorebug runs, as today.
- **Searching:** at most four windows without a game are searched at a time, the frontmost
  ones, as today. Windows with a game do not count toward that.
- **Window numbers** count up from 1 and are never used twice in one run.
- **Lines about the scorebug itself,** such as "Started.", have no number. A window that
  closes gets the line "Closed."
- **The same trouble in two windows** is logged for both. Today one would silence the other.

## Approaches

- **A part per window (picked):** a new class `Scorebug`, in a file of its own, has what
  belongs to one window: its watcher, live game, look, score, messages and log lines. `App`
  finds the windows, keeps the games for later, and hands shortcuts to the active one. More
  code moves, but windows cannot mix up each other's state.
- **Lists inside `App`:** less code moves, but every line has to pick the right window.
- **A process per window:** ruled out before. It has to be started once for each window.

## What changes

| Part | Change |
| :--- | :--- |
| `scorebug.py`, new | One window's scorebug |
| `app.py` | Finds windows, passes on shortcuts, saves the look, runs the main loop |
| `overlay.py`, `bar_overlay.py`, `notice.py` | The program can remove one for good; the first two tell their rectangle |
| `windows.py` | Tells whether this very window is active, and whether a rectangle is covered |
| `log.py` | Puts the number and process ID on lines about a window, in every thread |
| `watcher.py` | Its threads say which window they are for |

How a game is read does not change.

## Tests

- Two videos, a live game and a video, and two live games: each has its own score, all show
  at once, and one that closes or hides leaves the others alone.
- Shortcuts: only the active window's scorebug changes; nothing happens with none active;
  two windows of one browser are told apart.
- Look: a new scorebug starts with the one changed last, and later changes stay apart.
- Search limit: four windows without a game, and a fifth.
- Covering: each corner, the middle, right up to a corner, and an edge between two.
- Log: number and process ID on every line about a window, also from its threads.
- Existing tests that expect one scorebug to move between windows describe what this
  replaces. They are listed in the plan, each with what it becomes.

## Docs

README.md, docs/usage/scorebug.txt, docs/design/scorebug.md and
TODO.md.

## Not included

- Stopping a second scorebug from starting, which has its own TODO entry.

## Known limits

- A small window that lies on a scorebug but on no corner and not on the middle has the
  scorebug on top of it.
- Reading takes about 7 ms of processor time a picture. At 30 pictures a second, one video
  takes 21% of one processor, two take 39% and four 93%. More than four would fall behind.
