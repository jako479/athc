# athc — Integration & System Testing Design

How athc's **system/integration** tests are structured — a command invoked end-to-end, through the libraries, down to a real **output file**. Unit tests (components in isolation): [testing-unit.md](testing-unit.md). Conventions from Black, sqlfluff, pip-tools, sqlite-utils — see [reference-projects.md](reference-projects.md#testing-exemplars).

> First implemented: `athc profile check` — writes to **stdout**, not a file; same conventions apply, golden report under `expected/`.

## Tiers

- **Integration / system** — run a command via `CliRunner` through the libraries to a real output file, then assert on the produced file. (functional / e2e / system are used interchangeably; we say *integration*.)
- **Packaging check** — `CliRunner` tests the command object, not the installed script. A few tests `subprocess.run` the installed `athc` script to confirm it wires up and propagates exit codes. Keep it minimal.
- **A command that runs until it is stopped** (`autocontinue`, `scorebug`) is tested with its loop stubbed or on a stand-in desktop, never for real: the test would click in, or draw over, whatever is on the PC that runs it. `test_scorebug.py` has an autouse fixture that makes the scorebug's name count as taken, so a test that forgets a stub cannot start one.
- **By hand** — the scorebug on real games and real videos is `tests/ai_driven`, outside pytest: [testing-unit.md](testing-unit.md#by-hand).

## Framework

`pytest` + Click `click.testing.CliRunner` for in-process runs (`runner.invoke(main, [...], catch_exceptions=False)`, output to `isolated_filesystem()` / `tmp_path`). Mock external shell-outs at the call boundary.

## Config

Tests use an **isolated, empty config dir**, never the real `athc.toml`: the autouse `config_dir` fixture (root `tests/conftest.py`) monkeypatches `ATHC_CONFIG_DIR` to a `tmp_path`. Tests needing config write their `athc.toml` and league folder there with the shared `write_config` / `make_league` helpers (also in root `tests/conftest.py`). Subprocess packaging checks set `ATHC_CONFIG_DIR` in the child `env` explicitly. Tests of a team's files build a league with its `.lg2` and `.lge` through the fixtures in `tests/integration/conftest.py` (`build_league`, `lg2_league`, `pnfl_league`, the `team()` builder), shared by check-ppp, gameplan, profile and convert-pdb. The one exception is the shipped-config tests in `test_config.py`, which point `ATHC_CONFIG_DIR` at the repo's `config/release/` folder itself -- still never the machine config.

Tests never name a real league: test league folders use the neutral names in root `tests/conftest.py`, rules come from the tests' own `data/` files, and every shipped-file test runs once per league folder found in `config/release/`.

## Layout

`tests/integration/`, organized by command (not mirrored to modules):

```
tests/
  integration/
    conftest.py
    data/                  # real input files (.ply/.pln/.prf), named by scenario
    expected/              # committed expected-output files
    test_<command>.py      # one file per command
    README.md              # this tier's test matrix
```

Packaging checks live inline in the command's test file — no separate file, no marker.

## Input & expected data

Keep the two apart so source vs. target is obvious: **`data/` = source inputs, `expected/` = expected results.** Any real file used as an *expected* result goes in `expected/`, never mixed in with `data/`.

- **Input** — real files in `tests/integration/data/`, named by scenario, located via `Path(__file__).parent`. Reserve `tmp_path` for the command's *output* (scratch), never for committed inputs.
- **Expected** — committed files in `expected/`. For deterministic binary writers, compare the output **byte-for-byte**; where incidental bytes vary, compare **semantically** — reopen it with athc's reader and check the model. For **stdout**, compare to a golden `.txt`, normalizing the file path printed on each line so the comparison is machine-independent. Update an expected file only for an intended output change, after checking the new output.

## Test shape

Per command: build args → `CliRunner().invoke(main, [...])` in an isolated dir → assert `exit_code == 0` and the output exists → compare it to its expected file (byte or semantic). Parametrize over the `data/` ↔ `expected/` pairs. A stream that is one line is pinned whole (`result.stderr == "FAIL ...\n"`); a substring is for a line among many. The lines every command shares (no league, league not found, no rules, a TOML error, an OS error) come from the helpers in `tests/conftest.py`, so a wording change is one edit.

## Documentation

Same as unit: a per-tier matrix at `tests/integration/README.md` — each command/scenario, its test, status.
