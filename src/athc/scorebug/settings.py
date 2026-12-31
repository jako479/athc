"""The settings file: which keys do what, and the look used last.

All of the scorebug's settings are in a file of its own, `scorebug.toml`, which it makes
itself in athc's settings folder (`athc.config.config_dir()` / `ATHC_CONFIG_DIR`). It is
no part of `athc.toml`, and `athc config` does not know it.
"""

import tomllib
from pathlib import Path
from typing import Any

import tomlkit
from tomlkit.exceptions import TOMLKitError

from athc.config import config_dir
from athc.errors import (
    TOML_NOT_UTF8,
    ConfigFileError,
    invalid,
    reason_of,
    sentence,
    unknown_names,
)
from athc.fileio import atomic_write
from athc.scorebug import keys

FILE_NAME = "scorebug.toml"
FRESH = """\
# scorebug settings. Delete this file to get a fresh copy.
# Changes count from the next start.

[shortcuts]
# Ctrl, Alt, Shift or Win, joined with + to one key: a letter, a digit, F1 to F24,
# Plus, Minus, Left, Right, Up, Down, PageUp, PageDown, Home, End, Insert or Delete.
"""
SHORTCUTS = "shortcuts"
LAST_USED = "last_used"
LAST_USED_NOTE = "scorebug writes this part itself."


def folder() -> Path:
    """Return where the settings are kept: athc's settings folder."""
    return config_dir()


def _make_file(file: Path) -> None:
    """Make a settings file with the usual shortcuts."""
    lines = "".join(f'{action} = "{text}"\n' for action, text in keys.USUAL.items())
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(file, FRESH + lines, retry=False)
    except OSError as error:
        # What is in the way may be the folder, and then the line names that.
        raise ConfigFileError(reason_of(error), error.filename or file) from error


def _read(file: Path) -> tomlkit.TOMLDocument:
    """Return what the file has, in a form that can be written back."""
    try:
        # Notepad may put a mark at the start.
        text = file.read_text(encoding="utf-8-sig")
        # This one words a mistake as the rest of athc does.
        tomllib.loads(text)
        return tomlkit.parse(text)
    except OSError as error:
        reason = reason_of(error)
    except UnicodeDecodeError:
        reason = TOML_NOT_UTF8
    except (tomllib.TOMLDecodeError, TOMLKitError) as error:
        reason = sentence(f"Invalid TOML: {error}")
    raise ConfigFileError(reason, file)


def load_last_used(file: Path) -> dict[str, Any]:
    """Return what was kept for the next run, or nothing without a good file."""
    try:
        settings = tomllib.loads(file.read_text(encoding="utf-8-sig"))
        return dict(settings[LAST_USED])
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def save_last_used(file: Path, values: dict[str, Any]) -> None:
    """Keep something for the next run, and leave the rest of the file as it is.

    The file is read again every time, so a change the user made is never lost.
    Raise ConfigFileError if it cannot be kept.
    """
    if not file.exists():
        _make_file(file)
    settings = _read(file)
    part = tomlkit.table()
    part.add(tomlkit.comment(LAST_USED_NOTE))
    for name, value in values.items():
        part.add(name, value)
    if LAST_USED in settings:
        settings.remove(LAST_USED)
    settings[LAST_USED] = part
    _write(file, settings)


def _write(file: Path, settings: tomlkit.TOMLDocument) -> None:
    """Write the file in one go, so a crash never leaves half of it.

    Tried once and never waited for: a look is saved on the loop that draws the score,
    and the next change is saved again anyway.
    """
    try:
        atomic_write(file, tomlkit.dumps(settings), retry=False)
    except OSError as error:
        raise ConfigFileError(reason_of(error), file) from error


def _add_shortcuts(file: Path, missing: dict[str, str]) -> None:
    """Add shortcuts to the file, so they can be changed there."""
    settings = _read(file)
    if SHORTCUTS not in settings:
        settings[SHORTCUTS] = tomlkit.table()
    settings[SHORTCUTS].update(missing)  # type: ignore[union-attr]
    _write(file, settings)


def load_shortcuts(file: Path) -> dict[str, str]:
    """Return the shortcut for every action.

    Without a file, one with the usual shortcuts is made. A shortcut that is not in the
    file, such as a new one, is added to it. One that is gone is ignored.
    Raise ConfigFileError, with a line for each mistake, if anything is wrong.
    """
    if not file.exists():
        _make_file(file)
        return dict(keys.USUAL)
    settings = _read(file).unwrap()
    wrong = []
    wanted = settings.get(SHORTCUTS, {})
    if not isinstance(wanted, dict):
        wrong.append(invalid(SHORTCUTS, wanted))
        wanted = {}
    # One that is gone was put there by an earlier version, so it is no mistake.
    unknown = [
        *unknown_names(settings, (SHORTCUTS, LAST_USED)),
        *unknown_names(wanted, (*keys.USUAL, *keys.GONE), SHORTCUTS),
    ]
    mine: dict[str, str] = {}
    for action, text in wanted.items():
        if action not in keys.USUAL:
            continue  # gone, or unknown with its line already
        if not isinstance(text, str) or keys.read_shortcut(text) is None:
            wrong.append(invalid(action, text, SHORTCUTS))
        else:
            mine[action] = text
    if unknown or wrong:
        # The names that nobody knows come first, as everywhere in athc.
        raise ConfigFileError(unknown + wrong, file)
    missing = {name: text for name, text in keys.USUAL.items() if name not in mine}
    if missing:
        _add_shortcuts(file, missing)
    return keys.USUAL | mine
