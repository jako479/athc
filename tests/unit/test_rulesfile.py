"""Tests for athc.rulesfile.merge_rules_files: the files in order, every
problem of every file in one error."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from athc.errors import RulesFileError
from athc.rulesfile import merge_rules_files


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_each_file_is_merged_in_order(tmp_path: Path) -> None:
    first = _write(tmp_path / "a.toml", "key = 1\n")
    second = _write(tmp_path / "b.toml", "key = 2\n")
    seen: list[tuple[Path, Mapping[str, Any]]] = []

    def merge(data: Mapping[str, Any], errors: list[str], source: Path) -> None:
        seen.append((source, data))

    # A path may be text, and the paths any iterable.
    merge_rules_files(iter([str(first), second]), merge)
    assert seen == [(first, {"key": 1}), (second, {"key": 2})]


def test_no_file_is_an_error() -> None:
    def merge(data: Mapping[str, Any], errors: list[str], source: Path) -> None:
        raise AssertionError("nothing to merge")

    with pytest.raises(RulesFileError) as exc:
        merge_rules_files([], merge)
    assert str(exc.value) == "At least one rules file is required."


def test_every_problem_is_reported_in_file_order(tmp_path: Path) -> None:
    first = _write(tmp_path / "a.toml", "key = 1\n")
    missing = tmp_path / "missing.toml"
    third = _write(tmp_path / "c.toml", "key = 3\n")
    merged: list[Path] = []

    def merge(data: Mapping[str, Any], errors: list[str], source: Path) -> None:
        merged.append(source)
        errors.append(f"{source}: Invalid 'key={data['key']}'.")

    with pytest.raises(RulesFileError) as exc:
        merge_rules_files([first, missing, third], merge)
    # A file that cannot be read is skipped; the rest are still merged.
    assert merged == [first, third]
    assert exc.value.errors == [
        f"{first}: Invalid 'key=1'.",
        f"{missing}: The system cannot find the file specified.",
        f"{third}: Invalid 'key=3'.",
    ]
