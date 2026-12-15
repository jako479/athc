# config

Show, open, read or change the athc settings files, so users don't have to hunt for the hidden `%LOCALAPPDATA%\athc` folder:

- `athc.toml` holds the league in use (`[athc] league`) and each tool's app-wide settings.
- A league's `leagues\<NAME>\league.toml` holds its `path`, `team` and `ppp_path` under `[league]`, and `play_path` and `rollout_margin` under `[playpool]`; `rollout_margin`, a whole number from 0 to 2000, is edited in the file, not through `get`/`set`.

Usage, what each verb does, lines and exit codes: [usage/config.txt](../usage/config.txt).

## Tests

`pytest tests/integration/test_config.py` covers `path`, `edit`, `reveal` and `get` (app and Explorer launches mocked), alongside the shared league resolver; `set` is in `tests/integration/test_config_set.py`.

## How it works

- KEY (`league`, `path`, `play_path`, `team`, `ppp_path`) and KEYWORD (`athc`, `league`, `gameplan`, `profile`, `scheduler`) are matched without case by Click callbacks; a bad word gets Click's `Choice` wording.
- `settings_file(keyword, league)` picks the file for `path`, `edit` and `reveal`: `config_file()` for `athc` or no keyword, else the keyword's fixed file in the league's folder (`LEAGUE_FILES`), never a `gameplan_rules` or `profile_rules` list; a named league is checked even for `athc`, and `athc.toml`'s names never are, so these three still work for fixing it.
- `path` → `console.print` of the path.
- `edit` → create a missing `athc.toml`, fail on a missing league file, then `os.startfile(path)`; its `OSError` reaches `main` as a `FAIL` line.
- `reveal` → `click.launch(<file>, locate=True)`, or `click.launch(<folder>)` when the file is missing.
- `get` → `league` through `resolve_league()`; the other keys through `load_league_config()` and `LeagueConfig.path()` or `string()`; both check the names of each file they read and report every problem, a line each.
- `set` → `league` through `set_config_value()`, which does not check `athc.toml`'s names (tomlkit; a missing `[athc]` table leads the file, or ends it when a key sits above the first table), after the folder check; the other keys through `set_league_value()` (tomlkit too; a new key goes in its section, `[playpool]` for `play_path`, else `[league]`: on the line after its commented example, else after the section's last key); both write through `atomic_write`, so a failed write leaves the old file whole; then the `OK` line.

### Layout

```
src/athc/cli/config/
├── __init__.py     # the `config` group; KEY and KEYWORD matching; settings_file()
├── path.py         # print the file's path
├── edit.py         # open the file in its default app
├── reveal.py       # show the file in File Explorer
├── get.py          # print one setting
└── set.py          # write one setting, keeping comments

src/athc/config.py  # config_file(), league_file(), resolve_league(), the readers and writers (shared base module)
```

### Exit codes

| Exit | Meaning |
|---|---|
| `0` | **OK** — path or value printed, file opened or revealed, value written; an unset `ppp_path` is a `WARN` only. |
| `2` | **Usage** — unknown subcommand, KEY or KEYWORD, or bad arguments. |
| `2` | **FAIL** — no league set or no folder for it; a malformed `athc.toml` or `league.toml`, or one with an unknown name or a bad value; `get` of an unset `path`, `play_path` or `team`; a missing league file (`edit`) or `league.toml` (`set`); a file Windows cannot open (`edit`). |

### Boundaries

- Five thin commands and no domain logic.
- `get` and `set` are the only verbs that read `league.toml`; `path`, `edit` and `reveal` only locate the league's files.
- `set` writes `[athc] league` in `athc.toml`, `path`, `team` and `ppp_path` under `[league]` and `play_path` under `[playpool]` in `league.toml`; comments and other lines stay.
- Creates the settings folder and an empty `athc.toml` when missing; never creates a league file or a league folder.
- App and Explorer launches are mocked in tests ([../tests/integration/test_config.py](../../tests/integration/test_config.py)).
