# Scorebug in athc Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Copy the scorebug of athc-experiments into athc as the command `athc scorebug`, built and documented like every other athc tool.

**Architecture:** A byte-for-byte copy to the new places comes first, as one commit. Every later commit converts a part of the copy to athc: package name, console and run log, settings, command, tools, documents, packaging. The source project is only read.

**Tech Stack:** Python 3.13, Click, Rich, tkinter, OpenCV, Pillow, numpy, comtypes, windows-capture, winrt, tomlkit, pytest, uv, PyInstaller.

**Spec:** [docs/superpowers/specs/2026-12-31-scorebug-in-athc-design.md](../specs/2026-12-31-scorebug-in-athc-design.md)

**Source:** the athc-experiments project, in the folder beside athc, called SRC below. Its tracked files (`git -C SRC ls-files`) are the whole source; its working tree is clean.

## Global Constraints

- SRC is never changed: no write, no build, no `uv` command inside it.
- Nothing in athc may say or show where knowledge of the game's inner workings comes from, or state what the game's code does where the screen, the files or the manual do not show it.
- No expected value, fixture or assertion of a copied test changes to make it pass. A copied test that fails for a reason other than the conversions below is reported with its output, not edited.
- Every text file is UTF-8 with CRLF and a final newline. A copy keeps its bytes. A file written new is converted, and checked by counting bytes in Python.
- Dependencies change through `uv add` only.
- The code passes athc's ruff rules and pyright as they are. No rule is loosened, but `tools` is left out of ruff, as in SRC.
- One plain command per shell call. Never `uv run --with`. Never a compound command that has `git` in it.
- Commits: one short line of about 60 characters starting with `scorebug:`, no body, nothing about AI tools. Never commit to `main`, never merge, never push.
- Tests: only the ones a change affects. Never `uv run pytest` alone. The checks (`ruff check`, `ruff format`, `pyright`) run once, when all changes are complete.

## Review Focus

1. `scorebug.toml` has `shortcuts` as a plain value, a shortcut that is not text, or is no TOML: `FAIL` lines and exit 2, never a traceback. Test in Task 5.
2. `scorebug.toml` is garbage, a folder, or held open by another program: a look in it that makes no sense is the usual look, and a look that cannot be saved is one `WARN`. Test in Task 5.
3. A watcher thread says something after `run` has returned: the line is dropped, nothing raises. Test in Task 4.
4. The lazy import hides a broken bundle from `athc scorebug --help`: the bundle check in Task 10 starts the scorebug itself.
5. A video title with characters the console cannot show reaches the console now, as a `progress` line. Standard error replaces what it cannot encode; the reviewer confirms that no such line goes to standard output.

---

### Task 1: The copy, unchanged

**Files:** every tracked file of SRC named in the spec's table, at its new place. Nothing else.

- [ ] **Step 1: Write a copy script** in the scratchpad. It reads `git -C SRC ls-files`, maps each path by the spec's table, copies the bytes, and skips what the spec lists as not copied. Map `tests/test_*.py` and `tests/conftest.py` to `tests/unit/scorebug/`; `tests/frames|clips/` to `tests/unit/scorebug/data/`; `tools/` to `tools/scorebug/`; `docs/images/` to `docs/images/scorebug/`; `docs/design/TODO/<name>.md` to `docs/design/TODO/scorebug-<name>.md` (its `README.md` is not copied); `README.md` and `docs/usage/README.txt` to the scratchpad only, as the source for Task 9.
- [ ] **Step 2: Run it,** then have it compare the SHA-256 of every copy with its source and print the count and any difference. Expected: 0 differences.
- [ ] **Step 3: `.gitattributes`:** add the binary and text kinds the copy brings and athc lacks (compare SRC's file with athc's).
- [ ] **Step 4: Commit:** `scorebug: copy from athc-experiments, unchanged`. Note its hash: the final review reads the changes after it.

### Task 2: Text that athc may not hold

**Files:** `docs/design/scorebug.md`, `docs/superpowers/specs/2026-12-25-scorebug-own-clocks-design.md`, and whatever Step 1 finds.

- [ ] **Step 1: Search** every copied text file (documents, comments, test text) with the patterns the brief gives.
- [ ] **Step 2: Remove** each pointer to notes outside athc and each statement about the game's code. Keep what the scorebug does. Keep every table readable.
- [ ] **Step 3: Search again.** Expected: nothing.
- [ ] **Step 4: Commit:** `scorebug: drop text athc does not hold`. List every changed place in the report.

### Task 3: An athc package

**Files:**
- Modify: `pyproject.toml`, `uv.lock`, every `.py` under `src/athc/scorebug/`, `tests/unit/scorebug/`, `tests/ai_driven/`, `tools/scorebug/`.

**Interfaces:**
- Produces: the import name `athc.scorebug` and its sub-package `athc.scorebug.video`; the test data root `tests/unit/scorebug/data/`.

- [ ] **Step 1: Dependencies.** `uv add` with SRC's version rules: `comtypes`, `windows-capture`, `winrt-runtime`, `winrt-windows-foundation`, `winrt-windows-foundation-collections`, `winrt-windows-globalization`, `winrt-windows-graphics-imaging`, `winrt-windows-media-ocr`, `winrt-windows-storage-streams`. Raise `numpy`, `opencv-python`, `Pillow`, `rich` and `tomlkit` to SRC's lower limits. `uv add --dev websocket-client`.
- [ ] **Step 2: `pyproject.toml`:** package data `"athc.scorebug" = ["images/**/*.png", "fonts/*"]`; ruff `extend-exclude = ["tools"]` with SRC's comment. The entry point comes in Task 6.
- [ ] **Step 3: Imports.** `scorebug` becomes `athc.scorebug` in every import and in every string that names the package (resources, monkeypatch targets). `PACKAGE` goes. `ONLY_ONE` stays `"scorebug"`, so a standalone scorebug and athc's never run together.
- [ ] **Step 4: Paths.** The tests find their data under `data/`. The scorebug's `conftest.py` works beside athc's root `tests/conftest.py` and under `--import-mode=importlib`, `-n auto` and `filterwarnings = ["error"]`. Tests that open Tk windows share one `xdist_group` if they disturb each other.
- [ ] **Step 5: Run** `uv run pytest --no-cov tests/unit/scorebug`. Expected: every test passes, with only imports and paths changed.
- [ ] **Step 6: Commit:** `scorebug: athc package, dependencies and test paths`.

### Task 4: Messages through athc's console

**Files:**
- Create: `src/athc/scorebug/messages.py`, `tests/unit/scorebug/test_messages.py`
- Delete: `src/athc/scorebug/console.py`, `src/athc/scorebug/log.py`, `tests/unit/scorebug/test_console.py`, `tests/unit/scorebug/test_log.py`
- Modify: every module that imported them, and their tests.

**Interfaces:**
- Produces, in `athc.scorebug.messages`:

```python
Say = Callable[[str], None]
RARELY = 10.0

def connect(*, progress: Say | None = None, warn: Say | None = None,
            warn_traced: Say | None = None, fail: Say | None = None) -> None: ...
def disconnect() -> None: ...          # says nothing again
def about_window(tag: str) -> AbstractContextManager[None]: ...
def progress(text: str) -> None: ...   # every line starts with "[<tag>] " inside about_window
def progress_rarely(about: str, text: str) -> None: ...
def warn(text: str) -> None: ...
def warn_unexpected(error: Exception, then: str = "") -> None: ...  # call inside the except
def fail(text: str) -> None: ...
```

- [ ] **Step 1: Write `test_messages.py`:** nothing is said and nothing raises before `connect` and after `disconnect` (Review Focus 3); each call reaches its callback with the text; inside `about_window("1, process 7")` every kind starts with `[1, process 7] `, per thread; `progress_rarely` says the same subject of one window once in `RARELY` seconds and again after it, and another window's at once; `warn_unexpected` uses `warn_traced`, falls back to `warn`, and words the line as autocontinue words an unexpected error (read `src/athc/autocontinue/main.py`).
- [ ] **Step 2: Run it.** Expected: fails, the module is missing.
- [ ] **Step 3: Write `messages.py`.** It imports neither `athc.console` nor `logging`.
- [ ] **Step 4: Move every call** by the spec's table: a log-only line becomes `messages.progress`, the rare one `progress_rarely`, the log-only warning `messages.warn`, the line of a window that cannot be captured `warn_failed`. `Started.`, the version line and `Stopped.` go.
- [ ] **Step 5: Update the tests** that read the log or the console: they connect collecting callbacks and assert the same texts.
- [ ] **Step 6: Run** `uv run pytest --no-cov tests/unit/scorebug`. Expected: pass.
- [ ] **Step 7: Commit:** `scorebug: messages through athc's console and run log`.

### Task 5: Settings

All of the scorebug's settings stay in its own file, `scorebug.toml`, in athc's config folder. SRC's `settings.py` is ported as it is. This task was first built another way, with the shortcuts in `athc.toml` and the look used last in a second file, and was redone on the owner's word: see the spec's Settings section.

**Files:**
- Modify: `src/athc/scorebug/settings.py`, `tests/unit/scorebug/test_settings.py`, `src/athc/scorebug/app.py`, `src/athc/scorebug/look.py`, their tests.
- Delete: `src/athc/scorebug/errors.py`, `tests/unit/scorebug/test_errors.py`
- Not touched: `src/athc/config.py` and `config/release/athc.toml`. Nothing of the scorebug is in `athc.toml`.

**Interfaces:**
- Keeps, in `athc.scorebug.settings`, SRC's functions:

```python
FILE_NAME = "scorebug.toml"

def folder() -> Path: ...                                  # athc.config.config_dir()
def load_shortcuts(file: Path) -> dict[str, str]: ...      # raises ConfigFileError
def load_last_used(file: Path) -> dict[str, Any]: ...      # {} without a good file
def save_last_used(file: Path, values: dict[str, Any]) -> None: ...   # raises ConfigFileError
```

- [ ] **Step 1: `test_settings.py`** keeps every expected value. Only the file's place and the error class change: `folder()` is athc's config folder, and `SettingsError` is `ConfigFileError`. One test is new: a save that Windows refuses is not tried again.
- [ ] **Step 2: Run it.** Expected: fails where the module still raises `SettingsError`.
- [ ] **Step 3: `settings.py`:** the file is made with the usual shortcuts when it is missing; a shortcut that is missing from it is added; one of an earlier version (`keys.GONE`) is ignored; `[last_used]` is written with its note and the rest of the file is left as the user wrote it. It raises `ConfigFileError` with athc's wording (`athc.errors`), and writes in one go through `athc.fileio.atomic_write`, tried once.
- [ ] **Step 4: Callers.** `load_look`, `Look.save` and the start of `App` take the file, `folder() / FILE_NAME`, as in SRC. `App` says the shortcut list through `messages.progress`, naming that file. A look that is not saved stays one `WARN`: `Failed to save <what>: <path>: <reason>`
- [ ] **Step 5: Run** `uv run pytest --no-cov tests/unit/scorebug`. Expected: pass.
- [ ] **Step 6: Commit:** `scorebug: all settings in its own scorebug.toml`.

### Task 6: The command

**Files:**
- Create: `src/athc/cli/scorebug.py`, `tests/integration/test_scorebug.py`
- Modify: `pyproject.toml` (entry point `scorebug = "athc.cli.scorebug:scorebug"`), `src/athc/scorebug/app.py`, `tests/unit/scorebug/test_app.py`

**Interfaces:**
- Produces, in `athc.scorebug.app`:

```python
def run(*, progress: Say | None = None, warn: Say | None = None,
        warn_traced: Say | None = None, fail: Say | None = None) -> None:
    """Run until Ctrl+C. Raises AthcError("Failed to start: athc scorebug is already running.")
    and ConfigFileError before it starts."""
```

- [ ] **Step 1: Write `test_scorebug.py`,** with `run` stubbed, through `CliRunner`: `athc scorebug --help` shows the summary, the description and `Examples:` and exits 0; an option that does not exist is Click's usage error, 2; a missing module is exactly `FAIL Missing <module>. Reinstall athc.\n`, 2; `run` raising the already-running error is exactly `FAIL Failed to start: athc scorebug is already running.\n`, 2; a `ConfigFileError` with two lines is two `FAIL` lines, 2; `run` returning gives `Stopped.`, 0; `run` raising `KeyboardInterrupt`, which is Ctrl+C before it runs, is `FAIL Interrupted.`, 130; an unexpected error is the one place's line, 2. One packaging test runs the installed `athc scorebug --help` as a subprocess.
- [ ] **Step 2: Run it.** Expected: fails, the command is missing.
- [ ] **Step 3: Write the command** like `src/athc/cli/autocontinue.py`: the lazy import, the callbacks wired to `console.progress`, `console.warn`, `console.warn` with `exc_info=True` and `console.fail`. Summary: `Show a network-style score bug over the game.`
- [ ] **Step 4: `app.py`:** `main` and the argument parser become `run`. It connects the messages, claims the single run, and disconnects at the end. The log is no longer opened or closed here. What `main` caught and turned into an exit code is raised instead. Ctrl+C while it runs still ends the loop: its handler says `Ctrl+C pressed.` through `progress`, and `run` returns. The command then says `Stopped.` through `console.result`, as autocontinue does.
- [ ] **Step 5: `test_app.py`:** the tests of `main` test `run`; the rest stays.
- [ ] **Step 6: Run** `uv run pytest --no-cov tests/unit/scorebug tests/integration/test_scorebug.py`. Expected: pass.
- [ ] **Step 7: Commit:** `scorebug: the athc scorebug command`.

### Task 7: Tools and their pictures

**Files:** `tools/scorebug/*.py`, `tools/scorebug/README.md` (new).

- [ ] **Step 1: Paths and imports:** the tools import `athc.scorebug`, read `tools/scorebug/inputs/` and write to `docs/images/scorebug/`. Usage lines in their docstrings name the new paths.
- [ ] **Step 2: `README.md`:** one row per tool: what it draws, how to run it, what it needs.
- [ ] **Step 3: Run every tool** into a scratchpad folder where it can write elsewhere, else into the worktree, and compare each picture with SRC's `docs/images/`: the same bytes, or the same pixels once decoded; a JPG as `to_jpg.py` compares. A tool that draws ours with the code is expected to match exactly. Put the result of each tool in the report: matches, differs and how, or could not run and why.
- [ ] **Step 4: Leave `docs/images/scorebug/` as copied,** unless a picture differs for a reason that is right; say so in the report.
- [ ] **Step 5: Commit:** `scorebug: picture tools under tools/scorebug`.

### Task 8: Packaging

**Files:** `packaging/release-build.ps1`, `packaging/athc.iss` if it needs it, `docs/installer.md`.

- [ ] **Step 1: Merge** what SRC's `packaging/release-build.ps1` passes to PyInstaller for the scorebug (data, hidden imports, collected packages) into athc's.
- [ ] **Step 2: Build** with `packaging/release-build.ps1`. Expected: `dist/athc-<ver>-setup.exe`.
- [ ] **Step 3: Start the bundle's `athc scorebug`** with `ATHC_CONFIG_DIR` and `ATHC_LOG_DIR` set to scratchpad folders, wait for the shortcut list, end it. Expected: the list, no `FAIL`. If a scorebug is already running on this PC, the expected line is `FAIL Failed to start: athc scorebug is already running.`; say which it was.
- [ ] **Step 4: Commit:** `scorebug: in the installer`.

### Task 9: Documents and project files

**Files:**
- Create: `docs/usage/scorebug.txt`, `tests/unit/scorebug/README.md`
- Modify: `docs/design/scorebug.md`, `docs/design/scorebug-new-season.md`, `docs/design/scorebug-team-colors.md`, `docs/design/TODO/scorebug-*.md`, `tests/ai_driven/README.md`, the `README.md` files under `tests/unit/scorebug/data/`, `README.md`, `docs/README.md`, `docs/usage/README.txt`, `docs/design/architecture.md`, `docs/design/testing-unit.md`, `docs/design/testing-integration.md`, `tests/integration/README.md`, `TODO.md`, `docs/usage/CHANGELOG.txt`, `STATUS.md`, `WORKLOG.md`

- [ ] **Step 1: `docs/usage/scorebug.txt`,** from SRC's `README.md` and `docs/usage/README.txt`, in the layout of `docs/usage/autocontinue.txt`: usage, description, the shortcuts, settings, exit codes, what to do when something goes wrong.
- [ ] **Step 2: `docs/design/scorebug.md`:** athc's names, paths, command, settings and run log throughout; a Layout and a Boundaries section as in `docs/design/autocontinue.md`; what only a user needs points to the usage document.
- [ ] **Step 3: The other copied documents:** new paths, names and commands; every relative link and picture resolves. Check all links with a small script.
- [ ] **Step 4: athc's documents:** the scorebug in the layout and the conventions of `architecture.md` (the tool, `tools/`, `docs/images/`, its own settings file beside `athc.toml`, the lazy import, Ctrl+C as its normal end), in the folder map, in the usage README's command list, in the testing documents (the tier run by hand) and in the root README (what it is, how the hand-run test is started).
- [ ] **Step 5: Project files:** SRC's open `TODO.md` entries at the top of athc's, one line each, links fixed; one line under UNRELEASED in the CHANGELOG; an entry dated 2026-12-31 at the top of `STATUS.md` and of `WORKLOG.md`, in the form of the entries there.
- [ ] **Step 6: The test matrix** `tests/unit/scorebug/README.md` and the rows in `tests/integration/README.md`.
- [ ] **Step 7: Commit:** `scorebug: documents and project files`.

### Task 10: The review, the tests and the checks

- [ ] **Step 1: One fresh reviewer,** on Opus at high effort, reads the changes after Task 1's commit and the new files against the spec and `docs/design/architecture.md`. It runs no tests and no checks.
- [ ] **Step 2: Fix** every finding that should be fixed, major and minor alike.
- [ ] **Step 3: Run the tests,** after the last edit: `uv run pytest --no-cov tests/unit/scorebug tests/integration/test_scorebug.py tests/integration/test_config.py`, plus `tests/integration/test_autocontinue.py` if the locked `opencv-python` or `Pillow` changed, plus any other test file whose code changed. Then the checks, once: `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`. Fix the cause of a failure and rerun only that one.
- [ ] **Step 4: Commit:** `scorebug: review fixes`.

### Task 11: The test on real windows

Run it last, so that nothing else waits on it. Follow `tests/ai_driven/README.md`.

- [ ] **Step 1: Check first:** the desktop is unlocked, no scorebug is running, the game's folder is there. If one of them fails, do not start; say which in the report.
- [ ] **Step 2: Note the checksums** the README names, set the stage, start the games, run `run_scorebug.py --fresh`, look at the four scores, run `trial.py`, close, clean up, compare the checksums. Delete only what this run made.
- [ ] **Step 3: A part that cannot run unattended** is skipped and named in the report with its reason. Stop after 90 minutes at the latest and clean up.
- [ ] **Step 4: Add an entry** dated today under "Tried so far" in `tests/ai_driven/README.md`, commit: `scorebug: real-window test run of 2026-12-31`.

### Task 12: The game itself, by its picture

The game's own window is watched by its picture, with the code that watches a video. What athc-experiments has for a running game beyond that is not part of athc: `src/scorebug/live/`, its tests, their data and its documents.

- [ ] **Step 1: Remove** `src/athc/scorebug/live/` and what `scorebug.py` and `app.py` have only for it.
- [ ] **Step 2: Tests.** A test of what is removed goes with it. A test of what stays keeps its expected values, with the watcher as its source.
- [ ] **Step 3: The window alone.** `video/own_window.py` gets what `live/game.py` did with the window and nothing else: `find_place`, the full-screen rule, and the program that tells the game's own window. Its `OwnWindowWatcher` reads the pictures at that place and never searches. The game's message boxes count as the game for the shortcuts and for the log, and the game does not count toward the windows searched. The tests of these come back with their expected values.
- [ ] **Step 4: Documents:** what holds for a video also holds for the game itself, but for where its picture is.
- [ ] **Step 5: Run the tests:** `uv run pytest --no-cov tests/unit/scorebug tests/integration/test_scorebug.py`. Then the checks, once: `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`.
- [ ] **Step 6: Commit:** `scorebug: the game itself by its picture`.

### Task 13: Report

- [ ] **Step 1: Report** to the session that started this one: what was built, the tests with their count, each check with its result, the tools' comparison, the real-window test, every place Task 2 changed, the review's findings and what was done with each, and the real open choices met on the way. No merge.
