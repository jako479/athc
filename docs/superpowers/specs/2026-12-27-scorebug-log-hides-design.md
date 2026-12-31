# Scorebug: the log says why the score went away

## Why

The commish's scorebug was there and then gone when he ran it as administrator, and the log
could not tell why.

## Settled with the user

- One line when the score hides for a reason outside the game, one when it is back.
- Never for gameplay: that would be thousands of lines in a season. The game's own
  screens, halftime and menus count as gameplay here.
- The line names the app that is in front.
- The log says if the scorebug or the game runs as administrator, if the terminal was
  closed, and if a second scorebug was refused.

## Approaches

| Approach | |
| :--- | :--- |
| Each scorebug remembers why it is hidden, and logs only a change | **Picked** |
| Log at every look | Many lines a second |

## The lines

| Line | When |
| :--- | :--- |
| `Version: 0.1.0` | Right after `Started.` |
| `Administrator: yes` | After the version, only if the scorebug runs as administrator |
| `The scorebug is already running.` | A second one is refused; it is in the log now too |
| `Its terminal was closed.` | Closing that window ends the scorebug |
| `The game runs as administrator.` | Once for each game window, only if it does |
| `Hidden: chrome.exe is in front.` | A window lies over the score; without a name, `another window` |
| `Hidden: its shortcut was pressed.` | The look is the hidden one |
| `Hidden: its window is minimized.` | |
| `Hidden: its window is on another desktop.` | A virtual desktop of Windows |
| `Hidden: its window shows something else.` | Another tab, a closed tab or another video |
| `Hidden: the game's picture is not found.` | |
| `Hidden: its window cannot be captured.` | |
| `Shown again.` | The score is back after one of these |

A closed window or game has its line already: `Closed.`

## How it behaves

- Only a window that had a score gets these lines.
- One line for each change of the reason. Gameplay in between changes nothing.
- The app in front is named as it was when the score hid.
- The score hides and shows exactly as before.

## Tests

- Each reason, its return, and that gameplay and the game's own screens log nothing.
- `test_app.py` has a test that a second start leaves the log untouched. Its expected result
  changes, as the user decided: the line is added.

## Docs

`docs/design/scorebug.md`, `README.md` and `docs/usage/scorebug.txt`.
