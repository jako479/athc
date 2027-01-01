# Tool logs: own log files and log-only lines

## Why

The scorebug and autocontinue print their detail lines on the console. athc's rule
lets nothing reach the log except through the console, so a line meant for the log
has to be printed too. Those lines are for finding faults later, not for the person
watching.

## What changes

- A tool can write a line to the log only.
- `athc scorebug` and `athc autocontinue` each write their own log file.
- Their log lines leave the console. Their console lines stay on the console.
- Two scorebug lines get new wording.

## What does not change

- What any other line says, and every exit code.
- Every other command: its lines and `athc.log` stay as they are.
- The progress lines of `convert-pdb` and `generate-schedule`.

## Log files

| Command | Log file |
| :--- | :--- |
| `athc scorebug` | `athc-scorebug.log` |
| `athc autocontinue` | `athc-autocontinue.log` |
| every other command | `athc.log` |

- All three are in the same folder, with the same size limit and number of old files.
- A run of a tool writes only to the tool's own file: its start line, console lines,
  log lines, tracebacks and exit line.
- A message that names the log names the tool's own file.

## Scorebug lines

| On the console and in the log | In the log only |
| :--- | :--- |
| The shortcut list and `Press Ctrl+C in this window to stop.` | `Found the game picture: ...` |
| `Using league file: <league file>` | `Watching: <video>` |
| `Running without league file.` | `Score: ...` |
| `Ctrl+C pressed.` and `Stopped.` | `Hidden: <reason>.` and `Shown again.` |
| Every `WARN` and `FAIL` line but the one on the right | `Closed.` |
| | `Its terminal was closed.` |
| | `The clock on the field is not clear: ...` |
| | `Failed to listen for window changes of process <n>.`, as a warning |

New wording:

| Was | Now |
| :--- | :--- |
| `Team records: <league file>` | `Using league file: <league file>` |
| `Team records: from the stadium screen, as no league is set.` | `Running without league file.` |

## Autocontinue lines

| On the console and in the log | In the log only |
| :--- | :--- |
| `Watching for the Continue button. Press Ctrl+C to stop.` | `<name> label found at <x>, <y>.` |
| `Dry run: what it finds is reported, never clicked.` | `Return button found at <x>, <y>.` |
| Each setting's value, at the start and when it changes | `Waiting <n> seconds.` |
| `Game window active.` and `Waiting for the game window.` | `Return button clicked.` and `<button> clicked.` |
| The dry-run report | Every `... gone; not clicked.`, `... moved; not clicked.` and `... not found; not clicked.` line |
| Every `WARN` line | |
| `Ctrl+C pressed.` and `Stopped.` | |

## Approaches

| Approach | Trade-off |
| :--- | :--- |
| A tool writes its log-only lines with Python's logger; the console stays as it is (picked) | The smallest change, and how pdf-converter, pip and certbot write to their logs. |
| A new console call that only logs | Keeps one way in, but a console call that prints nothing is not what other tools do. |
| The console only prints, and every command logs its own lines | pdf-converter's full pattern, but it rewrites every command and changes `athc.log`. |

## The rule in architecture.md

| Was | Now |
| :--- | :--- |
| The console writes each log line itself, and no command touches `logging`. | The console writes the log line of every line it prints. A tool writes a line that is only for the log with the logger. |

The claim that the old rule is pdf-converter's pattern is removed: there the console
only prints.

## Documents and tests

- `docs/design/architecture.md`: the rule, the message kinds and the run log.
- `docs/design/scorebug.md` and `docs/usage/scorebug.txt`: the lines and the log file.
- The autocontinue design and usage documents: the lines and the log file.
- `docs/usage/README.txt` and `README.md`: the two new log files.
- `docs/usage/CHANGELOG.txt`: one line.
- Tests that expect a log line on the console expect it in the log instead.
- New tests: each tool's run writes to its own file and not to `athc.log`.

## My calls, for you to check

1. A run of a tool writes nothing to `athc.log`.
2. `Failed to retrieve screenshot: <reason>. Restart athc scorebug.` stays on the
   console, though the old scorebug only logged it, because it tells you what to do.
3. `Running without league file.` ends with a period, as athc's other lines do.
4. At the end of a game autocontinue's console shows only `Stopped.`; the line that
   found the results screen is in the log.

## Left to the builder

- How the run picks its log file from the command.
- The names of the new functions.
- A scorebug log-only line keeps its window tag, such as `[1, process 38792]`.
