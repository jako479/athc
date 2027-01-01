# Assistant to the Head Coach: athc

Game plan (.pln) editor, profile (.prf) editor, and other tools for Front Page Sports Football Pro '98 coaches and league managers.

athc runs on Windows only.

Current state and what's next: [STATUS.md](STATUS.md) · task list: [TODO.md](TODO.md)

## Install

End-user: run `athc-<ver>-setup.exe`. It needs no Python, uv or internet, installs per user, and puts `athc` on PATH.

Making a release (end users skip this): build the setup.exe with `packaging/release-build.ps1` and test it in Windows Sandbox with `packaging/release-test.ps1`; see [docs/installer.md](docs/installer.md).

## Commands

`athc --help` lists top-level commands
`athc <group> --help` lists subcommands
`athc <group> <subcommand> --help` for flags

`athc scorebug` shows a network-style score bug over the game, or over a video of it on YouTube or in Discord, until Ctrl+C: [docs/design/scorebug.md](docs/design/scorebug.md).

![Every look of the score bug](docs/images/scorebug/score-styles.png)

## Configuration

`athc` reads `%LOCALAPPDATA%\athc\athc.toml` for app-wide settings and `leagues\<NAME>\` next to it for each league (`league.toml` and rule TOMLs); missing file, table or key falls back to defaults. A league's `league.toml` can hold a tool's table too, with only the keys that differ (convert-pdb so far). `athc config set league NAME` picks the league.

```toml
[toolname]
setting = "value"
```

## Extending

Third-party packages add subcommands by registering entries under the `athc.commands` group in their own `pyproject.toml`:

```toml
[project.entry-points."athc.commands"]
mytool = "mypkg.cli:mytool"
```

The umbrella discovers them at runtime — no changes to `athc` needed.

See [docs/design/architecture.md](docs/design/architecture.md) for the full architecture and the conventions every command follows.

## Development

Install the project and its dev tools:

```
uv sync
```

Source runs read the dev config in `config/dev/` (a full `athc.toml` plus league folders) instead of the installed one: point `ATHC_CONFIG_DIR` at that folder. Git ignores `config/dev/`, so it holds your own settings; create it by copying `config/release/` to `config/dev/`. `ATHC_LOG_DIR` does the same for the folder of the run logs (`athc.log`, `athc-scorebug.log` and `athc-autocontinue.log`), so a dev run never writes the installed ones; set it the same way. For the VS Code terminal, in `.vscode/settings.json` (in a multi-root workspace, in the `.code-workspace` `settings` with `${workspaceFolder:athc}`; open a new terminal to pick it up):

```json
"terminal.integrated.env.windows": {
  "ATHC_CONFIG_DIR": "${workspaceFolder}/config/dev"
}
```

For F5, each `.vscode/launch.json` entry sets it on the debug process (terminal and launch `env` are independent; set both if you run both ways):

```json
{
  "name": "athc profile check",
  "type": "debugpy",
  "request": "launch",
  "module": "athc",
  "args": ["profile", "check"],
  "console": "integratedTerminal",
  "env": { "ATHC_CONFIG_DIR": "${workspaceFolder}/config/dev" }
}
```

For one shell session:

```powershell
$env:ATHC_CONFIG_DIR = "$PWD\config\dev"
```

### Tests

```
uv run pytest
```

Tests run in parallel, one worker per CPU core. Coverage runs with every test run and fails below 92%.

The real-game tests are slow and skipped by default; they play the game in Windows Sandbox:

```
uv run pytest --runslow tests/integration/test_autocontinue_game.py --no-cov
```

They need:

- Windows Sandbox, with its `wsb` command line.
- The installer, built with `packaging/release-build.ps1`.
- Football Pro '98 installed, and `ATHC_GAME_DIR` set once to the folder holding `FbPro98`: `setx ATHC_GAME_DIR E:\SIERRA`.
- The PC unlocked while they run.

Each test plays its own copy of the game, so your install, settings and leagues never change.

The scorebug has a test on real windows that is run by hand, and is not part of `uv run pytest`: two games and two YouTube videos at once. It takes over the mouse and the screen. Its steps are in [tests/ai_driven/README.md](tests/ai_driven/README.md); it starts with:

```
uv run python tests/ai_driven/stage.py copy E:\SIERRA\FbPro98 E:\SBTEST
uv run python tests/ai_driven/run_scorebug.py --fresh
```

`tools/scorebug/` holds the helper programs that draw the scorebug's pictures in `docs/images/scorebug/`: [tools/scorebug/README.md](tools/scorebug/README.md).

## License

[MIT](LICENSE).
