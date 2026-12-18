"""A tool's rules files: read in order, each laid over the ones before, with
every problem of every file reported together.

What a file may hold, and how one file's rules lie over another's, is the
tool's own: it passes `merge`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

from athc import tomlfile
from athc.errors import RulesFileError

type Merge = Callable[[Mapping[str, Any], list[str], Path], None]
"""Lays one parsed rules file over what the tool has merged so far: the
file's sections and keys, the list its problem lines go to, and its path."""


def merge_rules_files(paths: Iterable[Path | str], merge: Merge) -> None:
    """Read each rules file in order and hand it to `merge`.

    Raises:
        RulesFileError: no file given; or one line per problem, in file
        order: a file that cannot be read, and each line `merge` added.
    """
    path_list = [Path(p) for p in paths]
    if not path_list:
        raise RulesFileError("At least one rules file is required.")

    errors: list[str] = []
    for path in path_list:
        try:
            data = tomlfile.read(path, RulesFileError)
        except RulesFileError as e:
            errors.extend(e.errors)
            continue
        merge(data, errors, path)

    if errors:
        raise RulesFileError(errors)
