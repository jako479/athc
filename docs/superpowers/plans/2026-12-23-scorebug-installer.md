# Scorebug Installer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `dist/scorebug-<ver>-setup.exe`, which installs scorebug per user and puts `scorebug` on PATH, the way athc's setup.exe does.

**Architecture:** PyInstaller freezes scorebug into a one-folder bundle; Inno Setup wraps that folder, `README.txt` and `LICENSE.txt` into the setup.exe. The three build files are this repository's own copies of athc's, with everything athc-only removed.

**Tech Stack:** PowerShell, uv, PyInstaller, Inno Setup 6.

**Spec:** `docs/superpowers/specs/2026-12-23-scorebug-installer-design.md`

**Reference, read-only:** athc's build, in this repository: `packaging/release-build.ps1`, `packaging/athc.iss`, `packaging/entry.py`, `docs/installer.md`, `docs/usage/README.txt`. Copy from it; never import, call or change it.

## Global Constraints

- Follow `AGENTS.md` in the repository root; it wins over this plan.
- No file under `src/` or `tests/unit/scorebug/` changes, and no pytest test is added: the spec rules out a code change and an automated installer test.
- Never run the setup.exe or an uninstaller. Installing is Brian's hand check.
- If uv or Inno Setup 6 is missing, stop and report; do not install it.
- Shows as `Scorebug`; installs into `%LOCALAPPDATA%\Programs\Scorebug`; command `scorebug.exe`; setup file `scorebug-<ver>-setup.exe`.
- The version is read from `pyproject.toml` and stays `0.1.0`.
- AppId: `C76152F6-4CC7-403D-9E30-13B20F947A36`.
- The user's data folder is `%LOCALAPPDATA%\athc`.
- Every text file is UTF-8 without a BOM, CRLF line endings, a final newline. `.ps1` and `.iss` files hold ASCII only. A file a tool wrote with LF is converted before it is committed.
- Commit messages: one line, no body, no mention of any AI tool, no trailers.
- Work only on branch `worktree-scorebug-installer`. Never merge, never touch `main`.

## Review Focus

- A part scorebug only loads once a game is on screen is missing from the bundle (Windows' text reader, window capture, Tk's data): `--help` works but no score or team name ever shows. Pinned by Task 2, step 7.
- An image or font is missing from the bundle: picking a bar style fails. Pinned by Task 2, step 6.
- A PC with no Python and no Visual C++ runtime: scorebug must still start. Pinned by Task 2, step 6.
- The install folder is already on PATH (reinstall): it is not added twice, and uninstall removes only that entry. Pinned by the hand check in Task 3, step 1.
- Scorebug is running while the setup.exe or the uninstaller runs: Inno Setup's standard files-in-use handling shows, nothing fails silently. Pinned by the hand check in Task 3, step 1.

---

### Task 1: The user README

**Files:**
- Create: `docs/usage/scorebug.txt`

**Interfaces:**
- Produces: `docs/usage/scorebug.txt`, which Task 2's installer copies to the install folder as `README.txt`.

- [ ] **Step 1: Write `docs/usage/scorebug.txt`**

Plain text in the style of athc's `docs/usage/README.txt`: title underlined with `=`, section headings in capitals underlined with `-`, two blank lines before each section, lines wrapped at 76 columns, commands indented three spaces.

Sections, in this order. Text marked "from README.md" is copied from this repository's `README.md` with its wording unchanged, tables turned into aligned columns, and Markdown marks removed.

| Section | Content |
|---|---|
| Title `scorebug` | The opening paragraph, from README.md. |
| `WHAT YOU NEED` | 64-bit Windows, and Chrome, Edge or Discord's own program to watch in. Nothing else: scorebug brings its own Python, and installing needs no internet and no admin rights. No Windows version is named. |
| `INSTALLING` | Run `scorebug-<version>-setup.exe`. It installs to `%LOCALAPPDATA%\Programs\Scorebug` with `README.txt` (this file) and `LICENSE.txt` beside it. The Start menu's "Scorebug" folder has a shortcut to this README. |
| `RUNNING` | The Run steps and the paragraph after them, from README.md, with step 2 replaced by: open a new Command Prompt or PowerShell window and run `athc scorebug`. |
| `PICK A LOOK` | The whole section, from README.md, without the picture and the two sentences after it. |
| `GOOD TO KNOW` | The whole section, from README.md. |
| `WHEN SOMETHING GOES WRONG` | The whole section, from README.md. |
| `UNINSTALLING` | Uninstall Scorebug from Windows' Settings, under Apps. This also removes the settings file and the log. |

Nothing from README.md's Develop section goes in.

- [ ] **Step 2: Check the file**

Run in PowerShell:

```powershell
$b = [IO.File]::ReadAllBytes((Resolve-Path 'docs\usage\scorebug.txt')); "LF=$(($b -eq 10).Count) CR=$(($b -eq 13).Count) BOM=$($b[0] -eq 0xEF) last=$($b[-1])"
```

Expected: `LF` equals `CR`, `BOM=False`, `last=10`.

When `LF` and `CR` differ, convert the file and check again:

```powershell
$p = Resolve-Path 'docs\usage\scorebug.txt'; [IO.File]::WriteAllText($p, ([IO.File]::ReadAllText($p) -replace "`r?`n", "`r`n"), (New-Object System.Text.UTF8Encoding $false))
```

- [ ] **Step 3: Commit**

```bash
git add docs/usage/scorebug.txt
git commit -m "Add the scorebug user README"
```

---

### Task 2: The build

**Files:**
- Modify: `pyproject.toml`, `uv.lock` (through `uv add` only)
- Create: `packaging/entry.py`
- Create: `packaging/scorebug.iss`
- Create: `packaging/release-build.ps1`

**Interfaces:**
- Consumes: `docs/usage/scorebug.txt` from Task 1.
- Produces: `dist/scorebug/scorebug.exe` (the bundle) and `dist/scorebug-0.1.0-setup.exe`. `dist/` and `build/` are git-ignored already.

- [ ] **Step 1: Lock PyInstaller in a `build` dependency group**

Run: `uv add --group build pyinstaller`

Expected: `pyproject.toml` gains `build = ["pyinstaller>=..."]` under `[dependency-groups]`, and `uv.lock` changes.

- [ ] **Step 2: Write `packaging/entry.py`**

A module docstring saying scorebug's `main()` lives in `athc.scorebug.app`, which has no `__main__` guard, so the frozen build needs a script that calls it; then `from athc.scorebug.app import main` and `main()`.

- [ ] **Step 3: Write `packaging/scorebug.iss`**

Copy athc's `packaging/athc.iss` and change only this:

| Part | Change |
|---|---|
| Header comment, `#ifndef` checks | No `ConfigDir`. The six that stay: `AppVersion`, `StagingDir`, `DocsDir`, `LicenseFile`, `OutputDir`, `OutputBaseName`. |
| `[Setup]` | `AppId={{C76152F6-4CC7-403D-9E30-13B20F947A36}`. `Scorebug` wherever athc says `Assistant to the Head Coach`. Every other line as athc. |
| `[InstallDelete]` | As athc. |
| `[Files]` | Keep the bundle, the `*.txt` docs and the `LICENSE.txt` entries. Remove every config entry. |
| `[Icons]` | One: `{autoprograms}\Scorebug\README` to `{app}\README.txt`. |
| `[UninstallDelete]` | `{localappdata}\scorebug`. |
| `[Registry]`, `[Run]` | As athc. |
| `[Code]` | Keep `InitializeSetup`, `NeedsAddPath`, `RemoveFromPath`, `CurUninstallStepChanged`, with `Scorebug` in the message. Remove `InstalledBefore`; the two script-wide variables it shared become locals of `InitializeSetup`. |

Comments say `scorebug.exe` and `scorebug` where athc's say `athc.exe` and `athc`.

- [ ] **Step 4: Write `packaging/release-build.ps1`**

Copy athc's `packaging/release-build.ps1` and change only this:

| Part | Change |
|---|---|
| Names | `scorebug` wherever athc says `athc`: bundle `dist\scorebug`, setup `dist\scorebug-$version-setup.exe`, messages, comments. |
| `$release` | Removed, with its `/DConfigDir` argument. |
| PyInstaller options | `--onedir --console --name scorebug --noconfirm`, the same `--distpath`, `--workpath` and `--specpath`, then `--collect-data scorebug --collect-submodules winrt`, then `packaging\entry.py`. No `--copy-metadata`, no `--collect-binaries`. |
| Comment above the freeze | Why each option is there: `onedir` because onefile unpacks on every run; `--collect-data` because the images and fonts are loaded as package data, which import scanning does not find; `--collect-submodules winrt` because Windows' text reader loads `winrt` modules that no import names. |
| ISCC arguments | The six defines of step 3, and `packaging\scorebug.iss`. |

Everything else stays as athc: the version read from `pyproject.toml`, the search for `ISCC.exe`, the uv check, the throwaway Python 3.13 venv in `build\venv`, the locked export with `--no-dev --group build --no-emit-project`, the install of the project with `--no-deps`, `uv pip check`, and the closing summary.

- [ ] **Step 5: Run the build**

Run, in the background because it takes minutes:

```powershell
powershell -ExecutionPolicy Bypass -File packaging\release-build.ps1
```

Expected: the last lines are `Done.`, the bundle path and `Installer: ...\dist\scorebug-0.1.0-setup.exe` with its size.

- [ ] **Step 6: Check the bundle**

| Check | Passes when |
|---|---|
| `dist\scorebug\scorebug.exe --help` | Exit code 0, output starts with `usage: scorebug`. |
| Images | The count of `.png` files under `dist\scorebug\_internal\scorebug\images` equals the count under `src\athc\scorebug\images`. |
| Fonts | Every file in `src\athc\scorebug\fonts` is in `dist\scorebug\_internal\scorebug\fonts`. |
| Own runtime | `python313.dll` and `vcruntime140.dll` are under `dist\scorebug\_internal`. |

- [ ] **Step 7: Check what `--help` never loads**

| Check | Passes when |
|---|---|
| Tk's data | `init.tcl` and `tk.tcl` are somewhere under `dist\scorebug\_internal`. |
| Modules | PyInstaller's cross-reference of the build, in its work folder `build\pyinstaller\scorebug`, names each of: `winrt.windows.foundation`, `winrt.windows.foundation.collections`, `winrt.windows.globalization`, `winrt.windows.graphics.imaging`, `winrt.windows.media.ocr`, `winrt.windows.storage.streams`, `windows_capture`. |
| Nothing missing | PyInstaller's warnings file, in the same folder, lists none of `winrt`, `windows_capture`, `cv2`, `numpy`, `PIL`, `tomlkit`, `tkinter` as a missing module. |

When a check fails, add the PyInstaller option that fixes it to `release-build.ps1`, with its reason in the comment above the freeze, and run steps 5 to 7 again.

- [ ] **Step 8: Lint the entry script**

Run: `uv run ruff check .`
Expected: no errors.

Run: `uv run ruff format .`
Expected: no file under `src/` or `tests/unit/scorebug/` changes.

- [ ] **Step 9: Check line endings, then commit**

Run step 2 of Task 1 on `pyproject.toml`, `packaging\entry.py`, `packaging\scorebug.iss` and `packaging\release-build.ps1`. Expected for each: `LF` equals `CR`, `BOM=False`, `last=10`. `uv.lock` is the one exception: it stays LF.

```bash
git add pyproject.toml uv.lock packaging
git commit -m "Add the scorebug installer build"
```

---

### Task 3: The project docs

**Files:**
- Create: `docs/installer.md`
- Modify: `README.md`
- Modify: `docs/design/scorebug.md`, only if step 3 finds something the installer changes

**Interfaces:**
- Consumes: the file names and the PyInstaller options Task 2 ended with.

- [ ] **Step 1: Write `docs/installer.md`**

Modeled on athc's `docs/installer.md`, shorter. Sections:

| Section | Content |
|---|---|
| End-user flow | Download `scorebug-<ver>-setup.exe`; run it (no admin rights, no Python, no internet); open a new terminal and run `athc scorebug`. |
| The pattern | The two steps, PyInstaller then Inno Setup, and why a frozen bundle. It follows athc's installer. |
| Build | A table of the three `packaging/` files; a table of what the freeze needs beyond PyInstaller's defaults, one row per option Task 2 ended with; the one-time tooling (uv, Inno Setup 6, with athc's `winget` lines); the build command. |
| What the setup.exe does | The list in the spec's section of that name. |
| Install, upgrade, reinstall, uninstall | athc's table, with a `%LOCALAPPDATA%\athc` column that reads: not touched (scorebug makes it on first start); kept; unchanged; whole folder removed. |
| Checking by hand | There is no automated test. The checks: install, then `athc scorebug` from any folder in a new command prompt; the Start-menu README shortcut; a game shows the score and the team names, and a bar style shows; setup run again keeps the settings and adds no second PATH entry; setup run while scorebug is running shows Inno Setup's files-in-use page; uninstall removes the program, the PATH entry, the Start-menu folder and `%LOCALAPPDATA%\athc`. |

- [ ] **Step 2: Update `README.md`**

| Part | Change |
|---|---|
| New `## Install` section, before `## Run` | End user: run `scorebug-<ver>-setup.exe`; it needs no Python, uv or internet, installs per user and puts `scorebug` on PATH. Making a release: build the setup.exe with `packaging/release-build.ps1`; see `docs/installer.md`. |
| `## Run`, step 2 | Open a Command Prompt and run `athc scorebug`. |
| `## Develop` | Gains `uv run athc scorebug`, to run it from this folder without installing. |

- [ ] **Step 3: Read `docs/design/scorebug.md` end to end**

Update whatever the installer changes about what it says; leave it alone when nothing does.

- [ ] **Step 4: All four green**

Run each on its own, from the repository root:

```
uv run pytest
uv run ruff check .
uv run ruff format .
uv run pyright
```

Expected: pytest passes at or above the coverage floor; ruff check and pyright report no errors; ruff format changes no file.

- [ ] **Step 5: Check line endings, then commit**

Run step 2 of Task 1 on `docs\installer.md`, `README.md` and any other file this task changed. Expected for each: `LF` equals `CR`, `BOM=False`, `last=10`.

```bash
git add docs README.md
git commit -m "Document the scorebug installer"
```

- [ ] **Step 6: Report**

Report the setup.exe's path and size, the PyInstaller options used, the result of each check in Task 2, and the hand checks of step 1 that are still Brian's to do. Do not merge.
