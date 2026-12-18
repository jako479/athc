"""Tests for athc.tomlfile: reading a TOML file with the caller's error, and
the checks on a value's kind."""

from __future__ import annotations

from pathlib import Path

import pytest

from athc import tomlfile
from athc.errors import AthcError, ConfigFileError, RulesFileError

ERRORS = [ConfigFileError, RulesFileError]


def test_read_gives_the_sections_and_keys(tmp_path: Path) -> None:
    path = tmp_path / "a.toml"
    path.write_text("top = 1\n[section]\nkey = 'x'\n", encoding="utf-8")
    assert tomlfile.read(path, ConfigFileError) == {
        "top": 1,
        "section": {"key": "x"},
    }


def test_read_text_drops_a_byte_order_mark(tmp_path: Path) -> None:
    path = tmp_path / "a.toml"
    path.write_text("key = 1\n", encoding="utf-8-sig")
    assert tomlfile.read_text(path, ConfigFileError) == "key = 1\n"
    assert tomlfile.read(path, ConfigFileError) == {"key": 1}


@pytest.mark.parametrize("error", ERRORS)
def test_missing_file_raises_the_callers_error(
    tmp_path: Path, error: type[AthcError]
) -> None:
    path = tmp_path / "missing.toml"
    with pytest.raises(error) as exc:
        tomlfile.read(path, error)
    assert type(exc.value) is error
    assert str(exc.value) == f"{path}: The system cannot find the file specified."
    assert isinstance(exc.value.__cause__, OSError)


@pytest.mark.parametrize("error", ERRORS)
def test_not_utf8_raises_the_callers_error(
    tmp_path: Path, error: type[AthcError]
) -> None:
    path = tmp_path / "ansi.toml"
    path.write_bytes(b"# caf\xe9\nkey = 1\n")
    with pytest.raises(error) as exc:
        tomlfile.read_text(path, error)
    assert type(exc.value) is error
    assert str(exc.value) == f"{path}: Invalid TOML: Not UTF-8."


@pytest.mark.parametrize("error", ERRORS)
def test_bad_toml_raises_the_callers_error(
    tmp_path: Path, error: type[AthcError]
) -> None:
    path = tmp_path / "bad.toml"
    with pytest.raises(error) as exc:
        tomlfile.parse("key = \n", path, error)
    assert type(exc.value) is error
    assert str(exc.value).startswith(f"{path}: Invalid TOML: ")
    assert str(exc.value).endswith(".")


@pytest.mark.parametrize(
    ("value", "expected"),
    [(True, True), (False, False), (1, None), (0, None), ("true", None)],
)
def test_flag(value: object, expected: bool | None) -> None:
    assert tomlfile.flag(value) is expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [(5, 5), (0, 0), (-3, -3), (True, None), (False, None), (1.0, None), ("1", None)],
)
def test_whole(value: object, expected: int | None) -> None:
    assert tomlfile.whole(value) == expected
    assert type(tomlfile.whole(value)) is type(expected)


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0, 0), (-1, None), (64, 64), (True, None), (1.0, None)],
    ids=["min", "min-1", "a count", "true", "a float"],
)
def test_count(value: object, expected: int | None) -> None:
    assert tomlfile.count(value) == expected
    assert type(tomlfile.count(value)) is type(expected)


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0, 0), (-1, None), (100, 100), (101, None), (True, None), (50.0, None)],
    ids=["min", "min-1", "max", "max+1", "true", "a float"],
)
def test_percent(value: object, expected: int | None) -> None:
    assert tomlfile.percent(value) == expected
    assert type(tomlfile.percent(value)) is type(expected)
