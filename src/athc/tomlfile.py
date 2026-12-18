"""The TOML files a user edits, settings and rules alike: reading one, and
the checks on the kind of a value in it.

A reader says which error its kind of file raises (`ConfigFileError`,
`RulesFileError`); the reasons are the same for every file. A value check
gives the value back, or None for a bad one; the caller words the problem.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from athc.errors import TOML_NOT_UTF8, AthcError, reason_of, toml_reason


def read(path: Path, error: type[AthcError]) -> dict[str, Any]:
    """The file's sections and keys. `error`, naming the file, when it cannot
    be opened, is not UTF-8 or is not valid TOML."""
    return parse(read_text(path, error), path, error)


def read_text(path: Path, error: type[AthcError]) -> str:
    """The file's text, a UTF-8 byte-order mark (Notepad) dropped. `error`,
    naming the file, when it cannot be opened or is not UTF-8."""
    try:
        return path.read_text(encoding="utf-8-sig")
    except OSError as e:
        raise error(reason_of(e), path) from e
    except UnicodeDecodeError as e:
        # Saved as ANSI by an editor, an accent in a comment is enough.
        raise error(TOML_NOT_UTF8, path) from e


def parse(text: str, path: Path, error: type[AthcError]) -> dict[str, Any]:
    """`text`, read from `path`, as sections and keys. `error`, naming the
    file, when it is not valid TOML."""
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise error(toml_reason(e), path) from e


def flag(value: object) -> bool | None:
    """True or false."""
    return value if isinstance(value, bool) else None


def whole(value: object) -> int | None:
    """A whole number."""
    # TOML's true and false are not numbers here, though Python's bool is an int.
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def count(value: object) -> int | None:
    """A count, 0 or more."""
    n = whole(value)
    return n if n is not None and n >= 0 else None


def percent(value: object) -> int | None:
    """A whole-number percent, 0 to 100."""
    n = whole(value)
    return n if n is not None and 0 <= n <= 100 else None
