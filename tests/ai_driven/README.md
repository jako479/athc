# The AI-driven test

`athc scorebug` on real windows: two games and two YouTube videos at the same time. The
normal tests, in `tests/unit/scorebug`, use stand-ins for windows, so run this one after a
change to how the scorebug finds, follows or leaves windows. It is not part of
`uv run pytest`.

Most of it takes over the mouse and the screen, so the user of the PC must agree first.

| File | What |
| :--- | :--- |
| `stage.py` | Copies the game, opens the copies and the videos, and ends them again |
| `run_scorebug.py` | Runs the real `athc scorebug`, and keeps noting what it shows |
| `trial.py` | The checks. It prints `pass` or `FAIL` for each |
| `chrome_check.py` | Checks that Chrome tells where a video is, and that the scorebug stays on it |
| `desk.py` | What they share |

Everything it writes is in `%TEMP%\scorebug-ai-driven`, which `stage.py stop` deletes at
the end: its settings folder with
`scorebug.toml`, its run log, notes and the browser's profile. `desk.py` points
`ATHC_CONFIG_DIR` and `ATHC_LOG_DIR` there, so the user's own settings and run log are never
touched.

## Before

- **Never use the installed game.** Its folder has the files of the real league, and the
  user may have it open. An exhibition offers the league's teams.
- **The game does not open twice.** `stage.py` changes one letter in each copy, so that
  both open.
- **Note the checksums** of `PNFL.lge`, `PNFL.lg2`, `a.cfg` and `SETUP.INI` in the installed
  game's folder, to compare them at the end.
- **No other scorebug** may run, as the shortcuts only work in the first one.

## Steps

1. **Set the stage,** with two videos of the league's channel that are in the middle of a
   game:

   ```powershell
   uv run python tests/ai_driven/stage.py copy E:\SIERRA\FbPro98 E:\SBTEST
   uv run python tests/ai_driven/stage.py start E:\SBTEST "<link>&t=300s" "<link>&t=900s"
   ```

   Videos to pick from: [game-videos.md](../../docs/design/game-videos.md).

   The windows are placed for two monitors of 1920 x 1080. For others, change the places at
   the top of `stage.py`.
2. **Start a game in each copy,** by real mouse clicks: Game Type, Exhibition, two teams
   that have profiles, Accept, both on Computer, Accept, Game. Take other teams in each, to
   tell them apart. Not every team has a profile: Philadelphia had none, and the Giants,
   Vikings and Chargers worked. A game only goes on while it is the active window.
   The game only reacts to the real mouse. So this step needs full-screen control of the
   PC: ask for that at once. Clicks sent to the window in the background do nothing in
   the game, and asking for them only costs the user a prompt.
3. **Start the scorebug,** in a terminal of its own:

   ```powershell
   uv run python tests/ai_driven/run_scorebug.py --fresh
   ```

4. **Look at the scores.** Each scorebug must have the score, clock and down of its own game
   or video. No other window may cover one.
5. **Press a few real keys,** such as Ctrl+Alt+S, in each game and each video. `trial.py`
   hands the shortcuts over by itself, so it does not test the keyboard.
6. **Run the checks.** No window may cover the games and the videos.

   This one runs by itself. The user can go on working beside it, as it never makes a window
   the active one:

   ```powershell
   uv run python tests/ai_driven/trial.py windows
   ```

   - `windows`: covers, minimizes, moves and resizes each window. After a resize the
     scorebug has to be back on the video within 2 seconds.

   These need a click on the orange window, and then nobody may touch the mouse or the
   keyboard until it is gone:

   ```powershell
   uv run python tests/ai_driven/trial.py switching shortcuts fast
   ```

   - `switching`: another active window hides no score.
   - `shortcuts`: every shortcut, with another program active and then with each window.
   - `fast`: 960 shortcuts while the active window keeps changing. The settings file must
     stay valid and have the last look.
7. **Stop and start the scorebug in the middle of a play:** once with Ctrl+C, and once by
   killing it. The games must go on. Every score is back at its next scoreboard, all with
   the last look.
8. **Measure the load,** with everything and with the games alone.
9. **Close the windows one by one,** after another click on the orange window:

   ```powershell
   uv run python tests/ai_driven/trial.py closing
   ```

10. **Clean up:** end the scorebug with Ctrl+C, then run this, delete `E:\SBTEST`, and
    compare the checksums. `stop` also deletes the test's own folder in `%TEMP%`, and
    nothing else; if it cannot, it says why and ends with an error.

    ```powershell
    uv run python tests/ai_driven/stage.py stop
    ```

## The video in Chrome

`chrome_check.py` opens a Chrome of its own and drives it through Chrome's debugging port. So
it never takes the mouse or the keyboard, and its window lies behind all others. Run it after a
change to `chrome.py`, which it uses itself, or when a new Chrome or YouTube may have changed
something:

```powershell
uv run python tests/ai_driven/chrome_check.py "<link>&t=300s" "<link>"
```

Take a widescreen video and one of season 46 or 47, which is as wide as the game. All of it
takes about ten minutes. `views`, `once` or another part before the links does only that one.

With `run_scorebug.py --fresh` running, this checks that the scorebug itself stays on the video,
and that it is never on the miniplayer. Its window has to be in front for about a minute:

```powershell
uv run python tests/ai_driven/chrome_check.py score "<link>&t=300s"
```

## Tried so far

On 2026-12-31, as `athc scorebug` with its settings in `scorebug.toml`, everything passed on
two games and two videos: the four scores, real keys in both games, `windows` (45
checks), `switching`, `shortcuts`, `fast` and `closing` (38 checks), and a stop by Ctrl+C
and by killing it, with every score back in the look used last. Not tried: real keys in
the videos. The game's own window was not yet read by its picture then, as it is now:
that has not been tried on real windows.

On 2026-12-29 the scorebug ran on two videos in the test's own Chrome, 159, behind all other
windows. Right were: the first scoreboard, theater mode, a resize, scrolling, pausing by a key, a
click and from outside, 1.5 times the speed, four snaps on their very frame, the miniplayer,
another video and a closed tab. Full screen was not tried, as Chrome refuses it to a window that is
not active. Since then the scorebug no longer hides while the video is paused. The owner saw full
screen, precise seeking and the preview of the transparency work in their own Chrome.

On 2026-12-28 every part of `chrome_check.py` passed on Chrome 159, and `windows` passed on two
videos, both with an earlier version of the code.

On 2026-12-26, with an earlier version of these scripts, everything passed on two games
and two videos. Of the scripts as they are now:

- `shortcuts` and `fast` only ran on one video, and were changed a little since.
- `switching` and `closing` were not run yet.

## What can mislead

- **Typing in another window,** a chat for example, makes that one active. The shortcuts
  then rightly do nothing.
- **A tool that hides windows** before it takes a screenshot can hide the scorebug too. It
  stays away until it is started again. Allow Python in such a tool. The scorebug's
  windows and the orange window belong to the installed Python, not to the project's
  `.venv\Scripts\python.exe`, which only starts it: allow the installed one.
- **A scorebug that is started in the background** ignores Ctrl+C. Start it in a terminal
  of its own, as step 3 says.
- **A Chrome that is not the active window** cannot go to full screen. If `full` says so,
  run it again and leave the keyboard alone until it is done.
- **Halftime, statistics and the coin toss** hide a score. If one of them comes up during
  `windows`, run that one again.
- **"Failed to save ..."** in the run log means that another program had the settings
  file open at that moment, such as this test. The next change saves it.

## Not covered

- The game in full screen, `Screen=Std` in `SETUP.INI`. On today's Windows it needs an add-on
  such as cnc-ddraw. Click in the game once: the score bug has to stay above it.
- Discord, and more than two videos.
