from __future__ import annotations

import os
import re
import tomllib
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

from platformdirs import user_config_path

from athc import gametext
from athc.errors import (
    DIRECTORY_INVALID,
    FILE_NOT_FOUND,
    PATH_NOT_FOUND,
    TOML_NOT_UTF8,
    ConfigFileError,
    LeagueError,
    StrPath,
    dotted,
    invalid,
    reason_of,
    toml_reason,
    unknown_names,
)
from athc.fbpro98_play import CategoryLabels, DefensiveCategory, OffensiveCategory
from athc.fileio import atomic_write
from athc.playpool.reader import ROLLOUT_MARGIN

CONFIG_FILE = "athc.toml"
LEAGUES_DIR = "leagues"
LEAGUE_FILE = "league.toml"
LEAGUE_SECTION = "league"
LEAGUE_PATH_KEY = "path"  # [league] path: the folder holding the league's files
CATEGORIES_SECTION = "categories"
PLAYPOOL_SECTION = "playpool"
PLAY_PATH_KEY = "play_path"  # [playpool] play_path: the folder holding the plays
ROLLOUT_MARGIN_KEY = "rollout_margin"
ROLLOUT_MARGIN_MAX = 2000  # [playpool] rollout_margin allows 0 to this

# A settings file's known names: each maps to None for a key, or to the known
# names of the section it holds.
type Names = Mapping[str, Names | None]

# convert-pdb's settings, in athc.toml and, laid over them, in a league.toml.
_CONVERT_PDB_NAMES: Final[Names] = {
    "calculate_percentages": None,
    "include_category_worksheets": None,
    "exclude_sacks_from_pass_attempts": None,
    "deleted_plays": None,
    "category_order": dict.fromkeys(("run", "pass", "defense")),
}

# The names athc.toml may hold.
ATHC_TOML_NAMES: Final[Names] = {
    "athc": {"league": None},
    "autocontinue": dict.fromkeys(
        (
            "mouse_move_duration",
            "continue_pause",
            "halftime_pause",
            "drive_league_pregame",
            "plans_profiles_pause",
            "conditions_pause",
            "venues_pause",
        )
    ),
    "convert-pdb": _CONVERT_PDB_NAMES,
}

# The keys `[league]` in league.toml may hold.
LEAGUE_KEYS: Final = frozenset(
    {"path", "team", "ppp_path", "gameplan_rules", "profile_rules"}
)
# The keys `[playpool]` in league.toml may hold.
PLAYPOOL_KEYS: Final = frozenset({PLAY_PATH_KEY, ROLLOUT_MARGIN_KEY})
# The section each string setting of league.toml is in, for its messages.
_SECTION_OF: Final[Mapping[str, str]] = {
    **dict.fromkeys(LEAGUE_KEYS, LEAGUE_SECTION),
    PLAY_PATH_KEY: PLAYPOOL_SECTION,
}
# The keys of `[categories.offense]` / `[categories.defense]`: the game's names.
_CATEGORY_NAMES: Final[Mapping[str, frozenset[str]]] = {
    "offense": frozenset(m.long for m in OffensiveCategory),
    "defense": frozenset(m.long for m in DefensiveCategory),
}
# The names league.toml may hold: the league's own sections, and the tool
# sections it lays over athc.toml's.
LEAGUE_TOML_NAMES: Final[Names] = {
    LEAGUE_SECTION: dict.fromkeys(LEAGUE_KEYS),
    CATEGORIES_SECTION: {
        side: dict.fromkeys(names) for side, names in _CATEGORY_NAMES.items()
    },
    PLAYPOOL_SECTION: dict.fromkeys(PLAYPOOL_KEYS),
    "convert-pdb": _CONVERT_PDB_NAMES,
}

# The settings a command may find unset: what to call each, and the value
# word its `athc config set` form takes.
_NOT_SET: dict[str, tuple[str, str]] = {
    "league": ("League", "NAME"),
    "path": ("League files folder", "FOLDER"),
    "play_path": ("Play pool folder", "FOLDER"),
    "team": ("Team", "NAME"),
}


def not_set_line(key: str, way: str | None = None) -> str:
    """`<Setting> is not set. Run 'athc config set <key> <VALUE>'`, plus
    ` or pass <way>` when the command has a way around it, then the period."""
    what, value = _NOT_SET[key]
    tail = "" if way is None else f" or pass {way}"
    return f"{what} is not set. Run 'athc config set {key} {value}'{tail}."


def config_dir() -> Path:
    if override := os.environ.get("ATHC_CONFIG_DIR"):
        return Path(override)
    return user_config_path("athc", appauthor=False, ensure_exists=False)


def config_file() -> Path:
    """Path to the athc settings file (it need not exist)."""
    return config_dir() / CONFIG_FILE


def resolve_path(value: str | os.PathLike[str]) -> Path:
    """Resolve a path read from `athc.toml` against the config file's directory.

    Relative paths are taken under `config_dir()` (where `athc.toml` lives), so one
    `athc.toml` works unchanged in dev (`ATHC_CONFIG_DIR` -> repo `config/dev/`) and
    after install (`%LOCALAPPDATA%\\athc`); absolute paths are used as-is. This is
    the mainstream config idiom (ruff, mypy): config-relative, not CWD-relative.
    Paths passed on the CLI stay CWD-relative and must not go through here.
    """
    p = Path(value)
    return p if p.is_absolute() else config_dir() / p


def load_config(*, check: bool = True) -> dict[str, Any]:
    """`athc.toml` as parsed; `{}` when the file is absent. ConfigFileError,
    naming the file, when it cannot be opened or parsed or, when `check`, with
    one line per unknown section or key."""
    data, names = read_config()
    if check and names:
        raise ConfigFileError(names, config_file())
    return data


def read_config() -> tuple[dict[str, Any], list[str]]:
    """`athc.toml` as `load_config` gives it, and the line for each unknown
    section and key, unraised: a tool that checks its own section's values
    reports them after these, in one error. ConfigFileError when the file
    cannot be opened or parsed."""
    path = config_file()
    if not path.exists():
        return {}, []
    try:
        data = tomllib.loads(_read_text(path))
    except tomllib.TOMLDecodeError as e:
        raise ConfigFileError(toml_reason(e), path) from e
    return data, _unknown_names(data, ATHC_TOML_NAMES)


def _read_text(path: Path) -> str:
    """A settings file's text, a UTF-8 byte-order mark (Notepad) dropped.
    ConfigFileError, naming the file, when it cannot be opened or is not
    UTF-8."""
    try:
        return path.read_text(encoding="utf-8-sig")
    except OSError as e:
        raise ConfigFileError(reason_of(e), path) from e
    except UnicodeDecodeError as e:
        # Saved as ANSI by an editor, an accent in a comment is enough.
        raise ConfigFileError(TOML_NOT_UTF8, path) from e


def _unknown_names(
    table: Mapping[str, Any], names: Names, section: str | None = None
) -> list[str]:
    """Each name in `table`, a parsed settings file or one of its sections,
    that `names` lacks, in file order, nested sections included. A known name
    whose value is of the wrong kind is left to the command that reads it."""
    problems: list[str] = []
    for key, value in table.items():
        if key not in names:
            problems.extend(unknown_names({key: value}, (), section))
        elif (inner := names[key]) is not None and isinstance(value, Mapping):
            problems.extend(_unknown_names(value, inner, dotted(section, key)))
    return problems


def section_of(
    data: Mapping[str, Any],
    key: str,
    problems: list[str],
    parent: str | None = None,
) -> Mapping[str, Any]:
    """`data[key]` as a section; `{}` when absent. A value that is not a
    section reads as `{}` and its line goes to `problems`; `parent` is the
    section holding `key`, None at the top of the file."""
    value = data.get(key, {})
    if isinstance(value, Mapping):
        return value
    problems.append(invalid(key, value, parent))
    return {}


@dataclass(frozen=True, slots=True)
class LeagueConfig:
    """One league folder: its name, path and the settings of its
    `league.toml` — the string values of `[league]` and `[playpool]` in
    `values`, their arrays of strings in `lists` (missing file -> empty) —
    plus the play pool's rollout margin, the league's category labels and the
    whole parsed file in `tables`, for the tools' own sections."""

    name: str
    dir: Path
    values: dict[str, str]
    lists: dict[str, tuple[str, ...]] = field(default_factory=dict)
    categories: CategoryLabels = field(default_factory=CategoryLabels)
    tables: Mapping[str, Any] = field(default_factory=dict)
    rollout_margin: int = ROLLOUT_MARGIN

    def string(self, key: str) -> str | None:
        """`values[key]` without its outer spaces; None when absent or blank.
        ConfigFileError when the key was written as an array."""
        self._not_an_array(key)
        return self.values.get(key, "").strip() or None

    def path(self, key: str) -> Path | None:
        """`values[key]` as a path; relative values resolve against the league
        folder (the file that names them), like `resolve_path` for `athc.toml`.
        ConfigFileError when the key was written as an array."""
        self._not_an_array(key)
        raw = self.values.get(key)
        if not raw:
            return None
        return self._resolve(raw)

    def _not_an_array(self, key: str) -> None:
        # Checked here, not when the file is read: a value is checked by the
        # command that uses it.
        if key in self.lists:
            raise ConfigFileError(
                invalid(key, list(self.lists[key]), _SECTION_OF[key]),
                self.dir / LEAGUE_FILE,
            )

    def rules_file_path(self, filename: str) -> Path:
        """`<filename>` in the league folder, whether or not it exists."""
        return self.dir / filename

    def rules_file(self, filename: str) -> Path | None:
        """`<filename>` in the league folder, or None when absent."""
        candidate = self.rules_file_path(filename)
        return candidate if candidate.is_file() else None

    def rule_files(self, key: str, default: str) -> tuple[Path, ...]:
        """The ordered rule files for a tool: the array under `key` in
        `league.toml` when present (later files layer over earlier ones), else the
        fixed `<default>` file in the league folder when it exists, else nothing.
        ConfigFileError when the key was written as a single string."""
        if key in self.values:
            raise ConfigFileError(
                invalid(key, self.values[key], LEAGUE_SECTION), self.dir / LEAGUE_FILE
            )
        names = self.lists.get(key)
        if names:
            return tuple(self._resolve(name) for name in names)
        fixed = self.rules_file(default)
        return (fixed,) if fixed else ()

    def _resolve(self, value: str) -> Path:
        p = Path(value)
        return p if p.is_absolute() else self.dir / p


def leagues_dir() -> Path:
    return config_dir() / LEAGUES_DIR


def available_leagues() -> list[str]:
    """Folder names under `leagues\\`, sorted; empty when the folder is absent."""
    root = leagues_dir()
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if p.is_dir())


def league_dir(name: str) -> Path:
    """`leagues\\<name>`; LeagueError unless it is an existing direct subfolder.

    The name must be a single path segment so `..` or `a\\b` can never reach
    outside `leagues\\`; a blank name is refused too, since `leagues\\` joined
    with "" (or with spaces, which Windows trims) is the `leagues\\` folder.
    """
    # A name that is not one folder name has no folder of its own to name.
    if not name.strip() or name in (".", "..") or Path(name).name != name:
        raise LeagueError(f"League '{name}' not found.{_available()}")
    path = leagues_dir() / name
    if not path.is_dir():
        raise LeagueError(f"League '{name}' not found. No folder {path}.{_available()}")
    return path


def configured_league(*, check: bool = True) -> str | None:
    """`[athc] league` from `athc.toml`, or None when absent or blank.
    ConfigFileError, a line per problem, when `athc.toml` cannot be parsed,
    `[athc] league` is not a string or, when `check`, the file holds an
    unknown name."""
    data, names = read_config()
    problems = names if check else []
    value = section_of(data, "athc", problems).get("league")
    if value is not None and not isinstance(value, str):
        problems.append(invalid("league", value, "athc"))
    if problems:
        raise ConfigFileError(problems, config_file())
    return (value or "").strip() or None


def resolve_league(league: str | None = None, *, check: bool = True) -> str:
    """The league name to use. Priority: `league` arg -> `[athc] league`; a blank
    arg counts as not given. LeagueError when none is set or the folder is
    missing; `check` as for `configured_league`."""
    league = (league or "").strip() or None
    name = league or configured_league(check=check)
    if not name:
        raise LeagueError(f"{not_set_line('league', '--league')}{_available()}")
    league_dir(name)
    return name


def load_league_config(league: str | None = None) -> LeagueConfig:
    """Resolve the league and read `leagues\\<name>\\league.toml`.

    ConfigFileError with one line per problem: every unknown section and key,
    then every `[league]` and `[playpool]` value of the wrong kind and every
    bad label, each in file order. Set `ATHC_CONFIG_DIR` to override the
    config dir.
    """
    name = resolve_league(league)
    folder = league_dir(name)
    path = folder / LEAGUE_FILE
    if not path.is_file():
        return LeagueConfig(name=name, dir=folder, values={})
    try:
        data = tomllib.loads(_read_text(path))
    except tomllib.TOMLDecodeError as e:
        raise ConfigFileError(toml_reason(e), path) from e
    names = _unknown_names(data, LEAGUE_TOML_NAMES)
    bad: list[str] = []
    values: dict[str, str] = {}
    lists: dict[str, tuple[str, ...]] = {}
    categories = CategoryLabels()
    rollout_margin = ROLLOUT_MARGIN
    for key in data:  # file order
        if key == LEAGUE_SECTION:
            _string_values(section_of(data, key, bad), key, values, lists, bad)
        elif key == PLAYPOOL_SECTION:
            # One pass, so the section's bad values come out in file order.
            for setting, value in section_of(data, key, bad).items():
                if setting == ROLLOUT_MARGIN_KEY:
                    rollout_margin = _rollout_margin(value, rollout_margin, bad)
                else:
                    _string_values({setting: value}, key, values, lists, bad)
        elif key == CATEGORIES_SECTION:
            categories = _category_labels(section_of(data, key, bad), bad)
    if names or bad:
        raise ConfigFileError(names + bad, path)
    return LeagueConfig(
        name=name,
        dir=folder,
        values=values,
        lists=lists,
        categories=categories,
        tables=data,
        rollout_margin=rollout_margin,
    )


def _string_values(
    table: Mapping[str, Any],
    section: str,
    values: dict[str, str],
    lists: dict[str, tuple[str, ...]],
    problems: list[str],
) -> None:
    """Sort `table`, a part of `[section]`, into string values and arrays of
    strings; any other value goes to `problems`. Unknown keys are left out.
    Whether a key wants a string or an array is checked when a command asks
    for it."""
    for key, value in table.items():
        if _SECTION_OF.get(key) != section:
            continue
        if isinstance(value, str):
            values[key] = value
        elif isinstance(value, list) and all(isinstance(v, str) for v in value):
            lists[key] = tuple(value)
        else:
            problems.append(invalid(key, value, section))


def _rollout_margin(value: object, current: int, problems: list[str]) -> int:
    """`value` when it is a whole number from 0 to `ROLLOUT_MARGIN_MAX`; else
    `current`, and its line goes to `problems`."""
    # TOML's true and false are Python ints; neither is a distance.
    if (
        isinstance(value, int)
        and not isinstance(value, bool)
        and 0 <= value <= ROLLOUT_MARGIN_MAX
    ):
        return value
    problems.append(invalid(ROLLOUT_MARGIN_KEY, value, PLAYPOOL_SECTION))
    return current


def _category_labels(table: Mapping[str, Any], problems: list[str]) -> CategoryLabels:
    """`[categories.offense]` / `[categories.defense]` as the league's labels;
    each bad section or label goes to `problems`, in file order. Unknown keys
    are left out."""
    offense: Mapping[OffensiveCategory, str] = {}
    defense: Mapping[DefensiveCategory, str] = {}
    for side in table:
        known = _CATEGORY_NAMES.get(side)
        if known is None:
            continue
        value = section_of(table, side, problems, CATEGORIES_SECTION)
        labels = {name: label for name, label in value.items() if name in known}
        try:
            if side == "offense":
                offense = CategoryLabels.from_tables(labels, {}).offense
            else:
                defense = CategoryLabels.from_tables({}, labels).defense
        except ConfigFileError as e:
            problems.extend(e.errors)
    return CategoryLabels(offense, defense)


@dataclass(frozen=True, slots=True)
class Layered:
    """A tool's settings: its `athc.toml` section with the league's
    `league.toml` section laid over it, in `values`; the file that set each
    key, by key path, in `sources`, so a message names the file its value came
    from; and the problems met reading them, a `<file>: <reason>` line each,
    in `problems`, unraised: the tool reports them before its own bad values,
    in one error."""

    section: str
    values: Mapping[str, Any]
    sources: Mapping[tuple[str, ...], Path]
    problems: tuple[str, ...] = ()

    def source(self, *keys: str) -> Path:
        """The file that set the key at path `keys`; KeyError when none did."""
        return self.sources[keys]

    def invalid(self, *keys: str) -> str:
        """The line for the bad value at path `keys`, `<file>: Invalid ...`,
        naming the file that set it and the section holding it by its dotted
        name. KeyError when no file set it."""
        value: Any = self.values
        for key in keys:
            value = value[key]
        section = ".".join((self.section, *keys[:-1]))
        return f"{self.source(*keys)}: {invalid(keys[-1], value, section)}"


def layered_settings(section: str, league: LeagueConfig) -> Layered:
    """`[section]` of `athc.toml` with the league's `[section]` laid over it key
    by key: a key the league sets replaces the base's, except that two sections
    merge the same way, a key at a time; an array or a scalar replaces whole.
    Either section may be absent. `athc.toml`'s unknown names, and either
    section written as a plain value (read as absent), go to `problems`.
    ConfigFileError when `athc.toml` cannot be read."""
    base_path, league_path = config_file(), league.dir / LEAGUE_FILE
    data, base_problems = read_config()
    base_table = section_of(data, section, base_problems)
    league_problems: list[str] = []
    over = section_of(league.tables, section, league_problems)
    sources: dict[tuple[str, ...], Path] = {}
    base = _merge({}, base_table, base_path, (), sources)
    values = _merge(base, over, league_path, (), sources)
    # The values come from two files, so each line names its own.
    problems = (
        *(f"{base_path}: {reason}" for reason in base_problems),
        *(f"{league_path}: {reason}" for reason in league_problems),
    )
    return Layered(section=section, values=values, sources=sources, problems=problems)


def _merge(
    base: Mapping[str, Any],
    over: Mapping[str, Any],
    path: Path,
    prefix: tuple[str, ...],
    sources: dict[tuple[str, ...], Path],
) -> dict[str, Any]:
    """`base` with `over`, read from `path`, laid over it; each key `over`
    sets is recorded in `sources` under `prefix`. New tables are built, so
    neither input changes."""
    merged = dict(base)
    for key, value in over.items():
        keys = (*prefix, key)
        old = merged.get(key)
        if not (isinstance(value, Mapping) and isinstance(old, Mapping)):
            # Replaced whole: the keys of a table it replaces go with it.
            for stale in [
                k for k in sources if len(k) > len(keys) and k[: len(keys)] == keys
            ]:
                del sources[stale]
            old = {}
        if isinstance(value, Mapping):
            value = _merge(old, value, path, keys, sources)
        merged[key] = value
        sources[keys] = path
    return merged


def load_league(league: str | None = None) -> dict[str, str]:
    """The `[league]` and `[playpool]` string values of the resolved league's
    `league.toml`, for callers that only need the raw mapping."""
    return load_league_config(league).values


def set_config_value(key: str, value: str) -> Path:
    """Write `[athc] key = value` into `athc.toml`, keeping every comment and
    the file's layout (tomlkit). Creates the file, section or key as needed.
    Returns the path written; ConfigFileError when the file cannot be read or
    parsed, or `athc` is not a section. The file's names are not checked."""
    import tomlkit  # only this writer needs it
    from tomlkit.items import AoT, Table

    path = config_file()
    item = tomlkit.string(value)
    line = f"{tomlkit.key(key).as_string()} = {item.as_string()}\n"
    # Read through load_config, so a file it cannot read fails the same way.
    data = load_config(check=False)
    exists = "athc" in data
    old = _read_text(path) if path.exists() else ""
    document = tomlkit.parse(old)
    if not exists and all(isinstance(document[k], Table | AoT) for k in document):
        # tomlkit would add the table at the end; [athc] leads the file.
        text = f"[athc]\n{line}" + (f"\n{old}" if old.strip() else "")
    elif not exists:
        # A key above the first table belongs to no table, and an [athc]
        # put above it would take it in: the table goes at the end.
        table = tomlkit.table()
        table[key] = item
        document.append("athc", table)
        text = tomlkit.dumps(document)
    else:
        table = document["athc"]
        if not isinstance(table, MutableMapping):
            raise ConfigFileError(invalid("athc", data["athc"]), path)
        table[key] = item
        text = tomlkit.dumps(document)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(path, text)
    return path


def league_file(league: str | None, *, check: bool = True) -> Path:
    """The resolved league's `league.toml`, whether or not it exists.
    LeagueError when no league is set or its folder is missing; `check` as
    for `configured_league`."""
    return league_dir(resolve_league(league, check=check)) / LEAGUE_FILE


def set_league_value(league: str | None, key: str, value: str) -> Path:
    """Write `key = value` under its section in the league's `league.toml`
    (`[playpool]` for `play_path`, else `[league]`), keeping every comment
    and other line (tomlkit). Returns the path written.

    A key already there is changed in place. A new key goes on the line after
    its commented example (`# key = ...`) in its section, else after the
    table's last key line, never under the comment that opens the next table.

    A missing file or section is Windows' file-not-found ConfigFileError and
    nothing is written: athc does not repair a broken install. A malformed
    file is its parse error, as every reader prints it."""
    import tomlkit  # only this writer needs it

    path = league_file(league)
    text = _read_text(path)
    try:
        # Parsed by tomllib first so a malformed file gets the readers' wording.
        tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise ConfigFileError(toml_reason(e), path) from e
    document = tomlkit.parse(text)
    section = _SECTION_OF.get(key, LEAGUE_SECTION)
    table = document.get(section)
    if not isinstance(table, MutableMapping):
        raise ConfigFileError(FILE_NOT_FOUND, path)
    # A literal string keeps a Windows path's backslashes as typed, like the
    # shipped file's values; one holding a quote needs the escaped form.
    literal = "'" not in value and "\n" not in value
    item = tomlkit.string(value, literal=literal)
    line = f"{tomlkit.key(key).as_string()} = {item.as_string()}"
    if key not in table and (added := _add_line(text, section, key, line)) is not None:
        text = added
    else:
        table[key] = item
        text = tomlkit.dumps(document)
    atomic_write(path, text)
    return path


# Any table header.
_TABLE_HEADER = re.compile(r"\s*\[")


def _add_line(text: str, section: str, key: str, line: str) -> str | None:
    """`text` with `line`, a new key, added to `[section]`: after its
    commented example (`# key = ...`), else after the table's last key line,
    else after the header. None when no line is the `[section]` header (the
    table written another way): tomlkit adds the key then.

    tomlkit would add it after everything in the table, the comment that
    opens the next table included, so the line is placed by text."""
    # The section's header line, its name bare or quoted.
    own_header = re.compile(rf"\s*\[\s*([\"']?){re.escape(section)}\1\s*\]\s*(#.*)?")
    lines = text.split("\n")
    header = next(
        (i for i, raw in enumerate(lines) if own_header.fullmatch(raw.rstrip())),
        None,
    )
    if header is None:
        return None
    end = next(
        (i for i in range(header + 1, len(lines)) if _TABLE_HEADER.match(lines[i])),
        len(lines),
    )
    body = range(header + 1, end)
    example = re.compile(rf"\s*#\s*{re.escape(key)}\s*=")
    after = next((i for i in body if example.match(lines[i])), None)
    if after is None:
        # The last line that is neither blank nor a comment ends the last key,
        # a value written over several lines included.
        after = max(
            (i for i in body if lines[i].lstrip()[:1] not in ("", "#")),
            default=header,
        )
    lines.insert(after + 1, line)
    return "\n".join(lines)


def _available() -> str:
    names = available_leagues()
    if names:
        return f" Available: {', '.join(names)}."
    return f" No league folders under {leagues_dir()}."


def play_dir(play_path: StrPath) -> Path:
    """`play_path` when it is a folder whose name the game can store; else
    ConfigFileError, in Windows' words for a path that is not a folder, with
    the command that sets it."""
    path = Path(play_path)
    if not path.is_dir():
        reason = DIRECTORY_INVALID if path.exists() else PATH_NOT_FOUND
        raise ConfigFileError(f"{reason} Run 'athc config set play_path FOLDER'.", path)
    # The game plan writer stores the folder's name one byte per character.
    if not gametext.encodable(path.name):
        raise ConfigFileError(
            f"{gametext.FOLDER_NAME_UNSTORABLE} "
            "Run 'athc config set play_path FOLDER'.",
            path,
        )
    return path
