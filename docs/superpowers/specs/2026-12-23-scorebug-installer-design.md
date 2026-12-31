# Scorebug installer design

## Intent

A setup.exe so league members who are not developers can install scorebug and
run `athc scorebug` from any command prompt. It works like athc's installer, and
running it from a command prompt is on purpose: it gets them used to how athc
will work.

## Goals

- `scorebug-<ver>-setup.exe` needs no admin rights, no Python and no internet.
- After install, `athc scorebug` runs from any folder in a new command prompt.
- It behaves like athc's installer wherever scorebug has the same thing.

## Non-goals

- No Start-menu shortcut that starts scorebug.
- No settings file at install: scorebug makes `scorebug.toml` and its log
  folder itself on first start.
- No changelog.
- No automated installer test; the setup.exe is checked by hand.
- No change to scorebug's own code.

## Anti-goal

A build that needs the athc repository.

## Approaches

| Approach | Trade-off |
|---|---|
| Own copy of athc's build scripts (chosen) | Builds on its own; two scripts are near-duplicates of athc's. |
| Reuse athc's scripts | No duplication; needs an athc checkout, and athc's scripts gain switches. |
| Single exe, no installer | Nothing to install; no PATH entry, no uninstaller, unpacks on every start. |

Chosen because the request is "like athc's installer", and this repository
must build without athc.

## What the setup.exe does

- Shows as "Scorebug" and installs per user into
  `%LOCALAPPDATA%\Programs\Scorebug`. The command is `scorebug.exe`.
- Has its own app identity, not athc's.
- Installs on 64-bit Windows only.
- Refuses to install over a newer installed version; the same version or an
  older one is replaced in place.
- Wipes the old bundle's `_internal` folder before copying.
- Adds the install folder to the user's PATH.
- Installs `README.txt` and `LICENSE.txt` into the install folder, refreshed
  on every install.
- Adds a "Scorebug" Start-menu folder with one shortcut, to the README, and
  offers to open the README after install.
- Uninstall removes the program, its PATH entry, the Start-menu folder and
  the whole `%LOCALAPPDATA%\athc` folder, settings and logs included.
- Does nothing special while scorebug is running, as athc: Inno Setup's
  standard handling of files in use applies.

The version comes from `pyproject.toml`, which stays 0.1.0.

## Files

| File | What it is |
|---|---|
| `packaging/release-build.ps1` | Builds a throwaway venv from `uv.lock`, freezes scorebug, compiles `dist/scorebug-<ver>-setup.exe`. |
| `packaging/entry.py` | The script PyInstaller freezes; calls scorebug's `main()`. |
| `packaging/scorebug.iss` | The Inno Setup script. |
| `docs/usage/scorebug.txt` | The installed user guide: how to run it, the looks and shortcuts, good to know, the log. |
| `docs/installer.md` | How the setup.exe is built and what it does. |
| `pyproject.toml`, `uv.lock` | PyInstaller in a `build` dependency group, added with `uv add`. |
| `README.md` | Gains an Install section and a line on making a release. |

## The freeze

PyInstaller one-folder bundle with a console, as athc. It must carry
scorebug's images and fonts, which scorebug loads as package data. athc's
extras for subcommands and ortools do not apply. It collects every `winrt`
module, because Windows' text reader needs some that no import names.

## My calls

- `README.md`'s Run section says `athc scorebug`; `uv run athc scorebug` moves to
  Develop.
- The builder checks: the build finishes, the frozen `scorebug.exe --help`
  runs, and the bundle holds what scorebug only loads once a game is on
  screen: its images and fonts, Tk's data, and the modules for Windows' text
  reader and window capture. Installing the setup.exe
  and watching a game is the hand check.

## Left to the builder

- Any extra PyInstaller options the freeze turns out to need, each noted in
  `docs/installer.md`.
- The wording of `README.txt` and `docs/installer.md`.
