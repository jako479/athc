# athc installer

How the athc setup.exe is built, what it puts on disk, and how it is tested.

The build follows the `pdf-converter` tool.

## End-user flow

1. Download `athc-<ver>-setup.exe`.
2. Run it. No admin rights, no Python, no internet needed.
3. Open a new terminal and run `athc`.

## The pattern

Two tools, two steps:

1. PyInstaller freezes athc into a one-folder bundle: a small `athc.exe`
   launcher, a bundled Python interpreter, and every dependency.
2. Inno Setup compiles that folder, the release docs and the seed config into
   `athc-<ver>-setup.exe`: a per-user install, the install folder on the
   user's PATH, config seeded once, and an uninstaller.

Why a frozen bundle and not an installer that installs Python: the users are
not developers. The bundle needs no Python and no internet, and cannot collide
with a Python they already have.

## Build

The build files live in a top-level `packaging/` folder, the most common home
for them in Python apps that ship a Windows installer (Thonny, Rare, Cura,
Gaphor). `config/release/` holds the seed config that gets installed,
`athc.toml` and `leagues\`; the end-user docs it installs are `docs/usage/`.

| File | What it does |
|---|---|
| `packaging/release-build.ps1` | Installs the locked versions into a throwaway Python 3.13 build venv, freezes athc, then compiles `dist/athc-<ver>-setup.exe`, showing Inno Setup's messages. |
| `packaging/entry.py` | The script PyInstaller freezes; calls athc's `main()`. |
| `packaging/athc.iss` | The Inno Setup script. |
| `packaging/release-test.ps1` | Runs the setup.exe life cycle in Windows Sandbox. |
| `packaging/sandbox-steps.ps1` | The steps that run inside the sandbox. |

The build installs the exact versions in `uv.lock`, the ones the tests ran
against, and stops if `uv.lock` is out of date; this is the mainstream way
(Electrum, qutebrowser, Picard, Gaphor). PyInstaller is locked too, in a
`build` dependency group, and goes into the build venv only.

What the freeze needs beyond PyInstaller's defaults:

| Concern | Why | What the build does |
|---|---|---|
| Subcommands | athc finds its subcommands through `importlib.metadata` entry points, which load the modules by name from dist-info metadata. | Copies athc's metadata and every athc module into the bundle. |
| Package data | The autocontinue PNGs, the pdbtoexcel `.bin` resources and the scorebug's images and fonts are not found by import scanning. | Collects athc's data files. |
| ortools | ortools keeps its native DLLs in `ortools\.libs`, which PyInstaller cannot resolve and has no hook for. | Collects ortools' binaries. |
| winrt | The scorebug reads team names with Windows' text reader, which loads `winrt` modules that no import names. | Collects winrt's submodules; winrt's own PyInstaller hook brings the data file each of them reads. |

Build tooling, one time:

- uv: `winget install --id=astral-sh.uv -e`
- Inno Setup 6: `winget install JRSoftware.InnoSetup`
- For the test, Windows Sandbox and its `wsb` command line (Windows 11 24H2
  or newer): turn on Windows Sandbox in "Turn Windows features on or off", or
  run `Enable-WindowsOptionalFeature -FeatureName "Containers-DisposableClientVM" -All -Online`
  in PowerShell as Administrator, then restart.

Build, then test, from the repository root:

```
powershell -ExecutionPolicy Bypass -File packaging\release-build.ps1
powershell -ExecutionPolicy Bypass -File packaging\release-test.ps1
```

The build makes `dist\athc-<ver>-setup.exe`, with the version from
`pyproject.toml`.

## What the setup.exe does

- Shows as "Assistant to the Head Coach" (Apps & features, Start menu) and
  installs per user into `%LOCALAPPDATA%\Programs\Assistant to the Head Coach`.
  The command is `athc.exe`.
- Installs on 64-bit Windows only, since the bundled Python is 64-bit.
- Refuses to install over a newer installed version; the same version or an
  older one is replaced in place.
- Wipes the old bundle's `_internal` folder before copying, because
  PyInstaller renames internals between builds.
- Adds the install folder to the user's PATH.
- Installs the release docs into the install folder, refreshed on every
  install: every `.txt` in `docs/usage/` (`README.txt`, `CHANGELOG.txt` and
  one file per command) and `LICENSE.txt`. Adds an
  "Assistant to the Head Coach" Start-menu folder with a shortcut to the
  README and to each command's file, and opens the README after install.
- Seeds every file in `%LOCALAPPDATA%\athc` only if it is missing: `athc.toml`,
  and each league's `league.toml` and rule TOMLs. The one exception is under
  the table below.
- Uninstall removes the program, its PATH entry, the Start-menu folder and
  the whole `%LOCALAPPDATA%\athc` folder, user edits included. The
  scorebug's settings file, `scorebug.toml`, is in that folder too: the
  scorebug makes it itself the first time it runs, so it is never seeded.
- Does nothing special while `athc scorebug` or `athc autocontinue` is
  running: Inno Setup's standard handling of files in use applies.

The seeded `athc.toml` selects PNFL, and `leagues\PNFL\league.toml` points
`path` at `C:\SIERRA\FBPRO98` and `play_path` at `C:\SIERRA\FBPRO98\PNFL`. A
user sets those two when the game is elsewhere, and `team` to work on their
team's files (check-ppp, gameplan, profile, convert-pdb) or see its injured
players (injuries), with `athc config set`. Layout: [architecture.md](design/architecture.md#config).

## Install, upgrade, reinstall, uninstall

Upgrade and reinstall both mean running a setup.exe over an existing install;
the uninstaller does not run.

| | Program and docs (install folder) | `%LOCALAPPDATA%\athc` files | PATH entry |
|---|---|---|---|
| First install | installed | all seeded | added |
| Upgrade or reinstall | replaced | kept as they are; only missing files are added | kept |
| Over a newer version | refused, nothing changes | unchanged | unchanged |
| Uninstall | removed | whole folder removed, edits included | removed |
| Uninstall, then install | installed fresh | all seeded fresh | added |

When a release must replace a specific seeded file, its setup.exe gives that
one file its own overwrite entry, which applies only over a version older
than that release. So far:

- Each league's `gameplan.toml` over a version before 1.0.0, since athc can
  no longer read the 0.1.0 file.
- Each league's `profile.toml` over 1.0.0 or older, since its allowed lists
  name no special category and would now ban every punt and field goal.

## Config evolution

In-code defaults are authoritative. Every table and key in `athc.toml` is
optional; a missing one uses the tool's default.

A release that adds a tool's table:

1. The tool runs on its defaults; the user does nothing.
2. To customize, the user adds the table to their own `athc.toml`.

No migration step, no merge prompts, no clobber risk. Pattern follows
pgcli/mycli: a single self-documenting config, seeded once and left alone.

## Deprecation

When a tool sees a deprecated key: log a one-line startup warning, keep reading
it for 2-3 releases, then drop. Pattern follows VS Code's `deprecationMessage`.

## Testing

`packaging/release-test.ps1` runs the setup.exe in Windows Sandbox with no
network, which also proves it installs offline:

1. Silent install: program, docs, seeded config, shortcuts and PATH entry.
2. Every command and subcommand runs on the integration-test fixtures; reports,
   lists, diffs and schedules match the goldens; `config get league` prints the
   league `config set league` wrote. `autocontinue` and `scorebug`, which run
   until they are stopped, are started and must still run after 10 seconds;
   the scorebug must have listed its shortcuts, and its pictures, fonts and
   the modules it loads later must be in the bundle.
3. Upgrade over the install: a stale `_internal` file is gone, the docs are
   refreshed, an edited `athc.toml` and rule TOML are kept, a deleted seeded
   file comes back.
4. Upgrade over 0.1.0 (the installed version faked): each league's edited
   `gameplan.toml` and `profile.toml` are replaced, and every other edited
   file is kept. Over 1.0.0 (faked too): each `profile.toml` is replaced and
   an edited `gameplan.toml` is kept.
5. Over a newer version (the installed version faked one patch ahead): the
   setup.exe refuses and changes nothing.
6. Silent uninstall: the program, `%LOCALAPPDATA%\athc`, the Start-menu folder
   and the PATH entry are gone.

It prints PASS/FAIL lines, exits non-zero on any failure, and closes the
sandbox when done.
