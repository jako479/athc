# athc — Unit Testing Design

How athc's **unit** tests are structured — components in isolation. Integration tests (CLI → output file): [testing-integration.md](testing-integration.md). Conventions from llm, Flask, Poetry, dbt, CPython, Pillow, mutagen; see [reference-projects.md](reference-projects.md#testing-exemplars).

## Framework

`pytest`. src-layout → `tests/` at the repo root, beside `src/` (runs against the installed/editable package). `--import-mode=importlib` in `addopts` — modern default, and required because mirrored dirs reuse filenames (`test_reader.py` in several libs).

## Config

Unit tests use **no config** — components are called directly with constructed or committed inputs, never reading `athc.toml`. An autouse `config_dir` fixture (root `tests/conftest.py`) still points `ATHC_CONFIG_DIR` at an empty temp dir so nothing leaks to the real machine config; the few tests that load config use the shared `write_config` helper to write `athc.toml` there. A test needing the platformdirs default must `monkeypatch.delenv("ATHC_CONFIG_DIR", raising=False)`.

Tests never name a real league. A test of shipped league files runs once per league folder found in `config/release/` (`shipped_files` in root `tests/conftest.py`).

## Layout

Split by test type; `unit/` **mirrors** `src/athc/` so a file's tests are findable.

```
tests/
  conftest.py                  # shared fixtures: config_dir (autouse) + write_config
  unit/                        # isolated, fast; no IO (or only tmp_path); mirrors src/athc/
    fbpro98_play/
      conftest.py              # make_ply() byte-builder fixture
      data/                    # curated real .ply files
      test_reader.py
      test_model.py            # only where the model has logic
      test_labels.py
      README.md                # this library's test matrix
    scorebug/
      conftest.py              # real frames and clips; stand-ins for the window, Windows' events and the console
      data/                    # frames/, clips/: real pictures and clips
      test_<module>.py
      README.md                # the scorebug's test matrix
  integration/                 # CLI end-to-end → output files — see testing-integration.md
  ai_driven/                   # the scorebug on real windows, run by hand — not collected by pytest
```

A unit test exercises one component alone — no IO, or only `tmp_path`. Reading a small committed fixture still counts as unit.

The scorebug's tests came with it and go further than that where it has to be so: they read real frames and clips of games, a few open real windows on the desktop or ask Windows about them, and its `test_app.py` runs the whole tool on stand-ins for the windows. Its matrix has one row per file for the tests that came, and one per case for what athc added. Its styles for the PNFL (`prime_pnfl`, `world_pnfl`) and the league's game recordings are the tool's own data, not a league that a test names.

A test checks athc's behavior, so none:

- Restates constants (a `schema.py` checked against its own literals); the reader tests on real files pin them.
- Checks what Python's `dataclass` already does (a frozen instance refusing assignment).
- Lives in a `test_model.py` for a model with no logic of its own.

## Fixtures (binary inputs)

Mainstream binary parsers use **both**, split by purpose:

- **Real files** — valid-parse + regression against genuine structure you can't hand-encode. Curated handful (~6–10), not the whole corpus.
- **Constructed bytes** (`make_ply()` / `struct`) — malformed/edge cases (truncation, bad magic, size mismatch) and exhaustive coverage (every category code), where no real file fits and each case pins one defect.

Rule of thumb: real where it validates real-world fidelity; constructed where you need surgical control or full coverage — not "real wherever possible."

### Expected results

Keep expected values **inline** in the test (`@pytest.mark.parametrize` or a small `FixtureExpectation` dataclass) — `data/` holds the inputs, the test holds the answer. Only for genuinely large/opaque output (e.g. gameplan's 64-slot name dump) commit a plain `data/expected/*.txt` instead.

A test of an add, update or remove compares the **whole result** with plain equality: the original with exactly that change (a `copy.deepcopy` with the field assigned, list literals, a small builder, whole file text), never built by calling the code under test. A file model edited in place is compared with a copy taken before the edit, or with a fresh build. Where the change copies from a source, the source differs from the target in every part a copy could take, so a copy that takes more than asked shows. An order a seeded coin toss decides is pinned in full from one run. Command tests keep spot checks of what they set, written into a slot the test emptied first.

### Fixture data layout

Flat `<lib>/data/` folder. A real game file keeps its real name (`SF1YemTy.ply`), which ties it to its source; the matrix says what it covers. A constructed fixture encodes its scenario in the filename (`truncated-header.ply`, `empty.ply`). **Do not** mirror the league play-pool category folders — fixtures are organized by parser behavior, not football category (matches mutagen, CPython). Subfolder by parser concern (`valid/`, `malformed/`) only if a suite grows past ~30–40 files.

## Documentation

OSS treats the **test suite as the spec** (well-named tests + CI coverage), not formal traceability matrices. One lightweight addition:

- **Per-library test matrix** at `tests/unit/<lib>/README.md` — each case (normal / error / edge), the test that covers it, and status. Makes edge-case coverage scannable, which a coverage % can't.
- **One test per behavior**; parametrize input variants (e.g. one parametrized test over all category codes) rather than copy-pasting.
- These docs are the strategy/how; the per-library README is the what.

## Coverage

`coverage.py` (`pytest --cov`) measures which lines/branches the tests execute — a measurement *over* whatever suite runs, not a test tier of its own. It runs on every `uv run pytest`: `--cov=athc` is in `addopts`, and `fail_under = 92` fails the run if coverage drops. The floor catches a real drop; treat surprise gaps as missing tests, not a number to chase.

## Parallel runs

`pytest-xdist` runs the tests on one worker per CPU core: `-n auto --dist loadgroup` is in `addopts`. Tests that must not run at the same time share an `xdist_group`, which keeps them on one worker; the Windows Sandbox game tests do, since only one sandbox runs at a time. The scorebug's tests need none: each worker opens its own windows. A parametrize list must come out in the same order in every worker, so one built from a set is sorted.

The scorebug's tests on real windows need an unlocked PC: behind the lock screen Windows does not change the order of windows, and `test_windows_tells_what_is_in_front` fails.

## By hand

`tests/ai_driven` is the scorebug on two games and two YouTube videos at once. It takes over the mouse and the screen, needs the game installed, and is run step by step from its [README](../../tests/ai_driven/README.md), after a change to how the scorebug finds, follows or leaves windows. Its scripts are no `test_*.py`, so pytest never collects them.
