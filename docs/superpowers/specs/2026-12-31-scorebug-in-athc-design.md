# Scorebug in athc: design

## Intent

The scorebug of the athc-experiments project becomes the athc command `athc scorebug`.
Everything is copied: code, pictures, fonts, tests, tools, the tools' pictures and all
documents. athc-experiments is left exactly as it is: this is a copy, not a move.

The copy then becomes an athc tool like the others: athc's command line, errors, console,
run log, settings, tests layout, documents and project files.

## Goals

- `athc scorebug` does what `scorebug` does today, for the same windows, with the same
  looks and shortcuts.
- Its command, messages, log lines, errors, exit codes and settings follow
  `docs/design/architecture.md`, the way `athc autocontinue` does.
- Every test comes over and passes. The tools run and draw the same pictures as in
  athc-experiments.
- The documents and project files of athc describe it.

## Non-goals

- No change to what the scorebug shows, reads or draws.
- No new tests for the tools: their pictures are compared by hand.
- No own installer for the scorebug: athc's installer carries it.
- Nothing is read from, or moved over from, a standalone scorebug's settings folder.

## Anti-goals

- A change in athc-experiments.
- An expected value in a copied test changed to make it pass.
- A copied document that says or shows where knowledge of the game's inner workings comes
  from: see [Constraints](#constraints).

## Constraints

- athc is public. Nothing in it may say or show where knowledge of the game's inner
  workings comes from, or state what the game's code does where the screen, the files or
  the manual do not show it. In every copied document, comment and test text: a pointer to
  notes outside athc as the source goes, and so does a statement about the game's code. What the scorebug itself does stays.
- athc's rules for text files, code style, tests, documents and commits hold (`AGENTS.md`).
- Dependencies are added with `uv add`, never by hand.

## Approaches

1. **An athc tool package** (picked): the code under `src/athc/scorebug/`, the command in
   `src/athc/cli/scorebug.py`, converted to athc's console, run log, errors and settings.
   It is what "as is expected for athc" asks for, and how every other tool is built.
2. **Its own package beside athc, behind a thin command:** `scorebug` stays a package of
   its own and `athc scorebug` only calls its `main`. Little changes, but it keeps its own
   log, console, settings file and argument parser, so it is not an athc tool.
3. **A separate project that registers the command:** athc allows it, but the request is
   to have it in athc.

## Where everything goes

| From athc-experiments | To athc |
| :--- | :--- |
| `src/scorebug/` (code, `images/`, `fonts/`) | `src/athc/scorebug/` |
| none | `src/athc/cli/scorebug.py`, the Click command |
| `src/scorebug/console.py`, `log.py` | gone; what is left of them is `src/athc/scorebug/messages.py` |
| `src/scorebug/errors.py` | gone; `athc.errors` |
| `src/scorebug/settings.py` | `src/athc/scorebug/settings.py` |
| `tests/test_*.py`, `conftest.py` | `tests/unit/scorebug/` |
| `tests/frames/`, `clips/` | `tests/unit/scorebug/data/frames/`, `clips/` |
| none | `tests/integration/test_scorebug.py`, the command through `CliRunner` |
| `tests/ai_driven/` | `tests/ai_driven/` |
| `tools/*.py`, `tools/inputs/` | `tools/scorebug/`, `tools/scorebug/inputs/` |
| `docs/images/` | `docs/images/scorebug/` |
| `docs/design/scorebug.md` | `docs/design/scorebug.md` |
| `docs/new-season.md`, `docs/team-colors.md` | `docs/design/scorebug-new-season.md`, `docs/design/scorebug-team-colors.md` |
| `docs/design/TODO/<name>.md` | `docs/design/TODO/scorebug-<name>.md` |
| `README.md` and `docs/usage/README.txt`, what a user reads | `docs/usage/scorebug.txt` |
| `docs/installer.md`, `packaging/` | folded into athc's `docs/installer.md` and `packaging/` |
| `docs/superpowers/specs/`, `plans/` | the same folders in athc, as records of built work |
| `TODO.md`, the open entries | `TODO.md` |

Not copied: `pyproject.toml`, `uv.lock`, `AGENTS.md`, `LICENSE`, the dot files,
`packaging/scorebug.iss` and `packaging/entry.py`. What athc needs from them is merged into
athc's own.

Not part of athc either: `src/scorebug/live/`, with its tests, their data and its
documents. athc watches the game's own window by its picture, with the code that watches
a video. What that folder did with the window alone came along, as
`src/athc/scorebug/video/own_window.py`: the place of the picture worked out from the
window, the full-screen rule, and the game's message boxes counting as the game.

## The command

- `athc scorebug`, a leaf command built like `athc autocontinue`: `cls=AthcCommand`,
  `CONTEXT_SETTINGS`, a one-line summary of 55 characters or fewer that starts with a verb,
  a short description, and `Examples:`. It has no options: everything has a shortcut.
- The command imports the tool inside itself, so `athc --help` works on a broken install.
  A missing module is `FAIL Missing <module>. Reinstall athc.` and exit 2, with its test.
- The tool's entry is one function, `run(...)` in `src/athc/scorebug/app.py`, which takes
  what it says as callbacks, like `auto_continue`. The argument parser is gone.

| Case | Line | Exit code |
| :--- | :--- | :--- |
| Ctrl+C while it runs: the usual end | `Ctrl+C pressed.` then `Stopped.`, as autocontinue | 0 |
| Ctrl+C before it runs | `FAIL Interrupted.`, from the one place | 130 |
| A scorebug is already running | `FAIL Failed to start: athc scorebug is already running.` | 2 |
| A wrong name or value in `scorebug.toml` | one `FAIL <path>: <Sentence.>` each | 2 |
| A bug | the one place's `Unexpected error` line, the traceback in the run log | 2 |

## Messages and the run log

- The scorebug has no log and no console of its own. Every line goes through athc's
  console, and so into `athc.log`. `scorebug.log` and `%LOCALAPPDATA%\scorebug` are gone.
- The tool package never prints, never imports the console and never touches `logging`.
  `run(...)` hands its callbacks to `messages.py`, which the package's modules and threads
  call. `messages.py` also keeps the window's tag and the "not more often than every 10
  seconds" rule.
- A line about a window still starts with its tag: `[1, process 35988] Score: ...`.

| Was | Now |
| :--- | :--- |
| A line only in the log: a game found, its title, its score, why it hides, shown again, closed, the terminal closed, a clock that is hard to read | `progress`: on the console and in the log |
| `Started.` and the version | gone: the run log's first line has both |
| `Stopped.` | the command says it, as autocontinue |
| The shortcut list at the start | `progress` |
| A warning in the log only | `warn` |
| A window that cannot be captured: `Failed to retrieve screenshot: <reason>. Restart athc scorebug.` | `warn`, the traceback in the log |
| `WARN` and `FAIL` lines | `warn` and `fail` |
| An unexpected error that is retried | as autocontinue: `Unexpected <kind>: <text>.`, the log named the first time, then what it does |

- `WARN` and `FAIL` lines follow athc's wording rules. Every message and document that
  names the old program, file or folder names the new one: `athc scorebug` and
  `athc.log`. The settings file keeps its name, `scorebug.toml`.

## Settings

- **All of the scorebug's settings are in a file of its own,** `scorebug.toml`, in athc's
  config folder (`athc.config.config_dir()`), with `[shortcuts]` and `[last_used]` as in
  athc-experiments. It is not an athc config file: nothing of it is in `athc.toml` or in
  `config/release/athc.toml`, `athc.config` knows none of its names, and `athc config`
  does not show it.
- `src/scorebug/settings.py` is ported as it is, as `src/athc/scorebug/settings.py`:
  the file is made with the usual shortcuts when it is missing; a shortcut that is missing
  from it is added to it; a shortcut of an earlier version is ignored; `[last_used]` is
  written by the scorebug, with its note; the rest of the file is left as the user wrote
  it; and it is written in one go.
- Only three things differ from athc-experiments: the folder, the error class
  (`ConfigFileError`, with athc's wording, which the file's lines already had), and the
  write, which is `athc.fileio.atomic_write`.
- A look that makes no sense means the usual look, and a look that cannot be saved is one
  `WARN`, as in athc-experiments.

The first version of this design put the shortcuts into `athc.toml` and the look used
last into a second file, `scorebug-last-used.toml`. It was built that way and undone on
the same day, on the owner's word: all of its settings go to its own settings file, which
is made automatically.

## Errors

- `SettingsError` becomes `ConfigFileError`; `sentence` and `reason_of` become athc's, and
  `line_of` becomes the error's own path.
- The errors the scorebug raises and catches inside itself stay.

## Package and dependencies

- `pyproject.toml`: the `scorebug` entry point, the package data for `athc.scorebug`
  (`images/**/*.png`, `fonts/*`), `tools` left out of ruff as in athc-experiments.
- New dependencies, with athc-experiments' version rules: `comtypes`, `windows-capture`
  and the seven `winrt` packages. The ones both projects have (`numpy`, `opencv-python`,
  `Pillow`, `rich`, `tomlkit`) take athc-experiments' lower limits, since the picture
  reading was tuned and tested on those versions. `websocket-client` joins the dev group,
  for the Chrome check.
- The code passes athc's ruff rules and pyright as they are; no rule is loosened for it.

## Tests

- Every test file keeps its name, in `tests/unit/scorebug/`, with its data under `data/`.
- In a copied test only imports, paths and the names of what athc replaced may change. The
  tests of the replaced parts (console, log, errors, the old `main`) are rewritten for what
  replaces them. `test_settings.py` stays, with only the file's place and the error class
  changed. No other expected value changes: a copied test that fails for another reason is
  reported, not edited.
- New: `tests/integration/test_scorebug.py`, the cases in the table above and the help.
- `tests/ai_driven/` stays a test run by hand, outside `uv run pytest`.
- `tests/unit/scorebug/README.md` is the test matrix, and the integration matrix gets its
  rows.

## Tools and their pictures

- The tools go to `tools/scorebug/`, their inputs beside them, and draw into
  `docs/images/scorebug/`. `tools/scorebug/README.md` says what each one draws and how to
  run it.
- The pictures in `docs/images/scorebug/` are the copies from athc-experiments.
- Each tool is run once and its picture compared with athc-experiments' one. No tests.

## Documents and project files

- `docs/design/scorebug.md`: how it works, the layout and the boundaries, with athc's
  names; what a user needs is in `docs/usage/scorebug.txt`, in the layout of the other
  usage documents.
- `README.md`, `docs/README.md`, `docs/usage/README.txt`, `docs/design/architecture.md`,
  the two testing documents and `docs/installer.md` get what the scorebug adds.
- `TODO.md` gets the open entries, one line each, at the top; the finished ones are not
  brought over. `docs/usage/CHANGELOG.txt` gets one line under UNRELEASED. `STATUS.md` and
  `WORKLOG.md` get an entry at the top, dated today.

## Packaging

- `packaging/release-build.ps1` gets what the scorebug's own build needed. The setup is
  built once, and `athc scorebug --help` is run from the bundle.

## Left to the builder

- Names inside `messages.py`, and how the callbacks reach each module.
- How the scorebug's `conftest.py` joins athc's.
- The exact summary and help text, inside the rules above.

## Calls made without asking

The request said that questions wait until the end, so these were decided here:

1. The lines that were only in the scorebug's log now also show on the console.
2. The finished TODO entries stay behind; athc gets one CHANGELOG line.
3. The old specs and plans are copied as records.

Two more calls were undone by the owner: the shortcuts in `athc.toml` with the look used
last in a second file (see [Settings](#settings)), and the old paths in the copied
documents, which now name where each thing is in athc.
