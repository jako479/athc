"""Tests for athc.fbpro98_injury.model: `InjuryFile.validate()` on models built
in Python, each rule at its limit and one past it."""

from __future__ import annotations

import re

import pytest

from athc.fbpro98_injury import InjuryFile

# injury.md section 1: 2 bytes of group count, then 2 per offset and each name
# with its NUL, at most 0xFFFF after the size field.
SIZE_LIMIT = 65535


def _rejects(injury: InjuryFile, message: str) -> None:
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
        injury.validate()


def test_valid_file_passes():
    InjuryFile(names=["Mild concussion", ""]).validate()


@pytest.mark.parametrize("names", [[""], ["Mild concussion"]])
def test_one_name_is_enough(names: list[str]):
    InjuryFile(names=names).validate()


def test_no_names_rejected():
    _rejects(InjuryFile(), "names: Must hold at least 1 name, got 0")


def test_name_outside_the_code_page_rejected():
    _rejects(
        InjuryFile(names=["Mild concussion", "\U0001f600"]),
        "names[1]: Must be in the Windows ANSI code page",
    )


def test_name_with_nul_rejected():
    _rejects(
        InjuryFile(names=["Mild concussion", "Sprained ankle", "Sore\x00knee"]),
        "names[2]: Must hold no NUL character",
    )


@pytest.mark.parametrize(("length", "ok"), [(65530, True), (65531, False)])
def test_size_limit(length: int, ok: bool):
    # One name: 2 (group count) + 2 (offset) + length + 1 (NUL).
    injury = InjuryFile(names=["A" * length])
    if ok:
        injury.validate()
    else:
        _rejects(injury, "names: Must fit 65535 bytes after the size field, got 65536")


@pytest.mark.parametrize(("length", "ok"), [(65530, True), (65531, False)])
def test_accented_name_counts_encoded_bytes(length: int, ok: bool):
    # One byte each in the code page, as many as the ASCII limit.
    injury = InjuryFile(names=["é" * length])
    if ok:
        injury.validate()
    else:
        _rejects(injury, "names: Must fit 65535 bytes after the size field, got 65536")


def test_size_limit_counts_every_offset():
    # Three names: 2 + 3 * 2 + the names' bytes + 3 NULs.
    longest = SIZE_LIMIT - 2 - 6 - 3 - 2
    InjuryFile(names=["A" * longest, "B", "C"]).validate()
    _rejects(
        InjuryFile(names=["A" * (longest + 1), "B", "C"]),
        "names: Must fit 65535 bytes after the size field, got 65536",
    )


def test_first_problem_in_order_reported():
    _rejects(
        InjuryFile(names=["\U0001f600", "Sore knee", "", "Sore\x00knee"]),
        "names[0]: Must be in the Windows ANSI code page",
    )


def test_name_checked_before_size():
    _rejects(
        InjuryFile(names=["A" * SIZE_LIMIT, "Sore\x00knee"]),
        "names[1]: Must hold no NUL character",
    )
