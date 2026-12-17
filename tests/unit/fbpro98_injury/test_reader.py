"""Tests for athc.fbpro98_injury.reader.

Real fixtures in data/ (the game's injury.dat, and msg.dat with the same
layout) cover whole-file parsing; built bytes cover each check and limit no
real file holds.
"""

from __future__ import annotations

import re
import struct
from pathlib import Path

import pytest

from athc import gametext
from athc.fbpro98_injury import (
    InjuryFile,
    InvalidInjuryError,
    parse_injury,
    read_injury,
)

# Copies of the game folder's injury.dat and msg.dat.
FIXTURE_DIR = Path(__file__).resolve().parent / "data"
MSG = FIXTURE_DIR / "msg.dat"

# injury.md section 5: the sample's 34 strings, in file order.
INJURY_NAMES = [
    "Mild concussion",
    "Sprained ankle",
    "Broken ankle",
    "Ruptured tendon",
    "Sprained wrist",
    "Broken thumb",
    "Broken collarbone",
    "Broken hand",
    "Sore back",
    "Strained back",
    "Ruptured disk",
    "Strained chest muscle",
    "Fractured rib",
    "Torn ligaments",
    "Sore ankle",
    "Strained hamstring",
    "Fractured femur",
    "Hip pointer",
    "Hip fracture",
    "Dislocated hip",
    "Sore knee",
    "Hyper-extended knee",
    "Knee-cartilage injury",
    "Turf toe",
    "Strained calf",
    "Broken leg",
    "Sore neck",
    "Neck strain",
    "Neck sprain",
    "Ruptured neck disk",
    "Bruised shoulder",
    "Dislocated shoulder",
    "Torn rotator cuff",
    "",
]


def _rejects(buffer: bytes, message: str) -> None:
    with pytest.raises(InvalidInjuryError, match=f"{re.escape(message)}$"):
        parse_injury(buffer)


def _with_size(buffer: bytes, size: int) -> bytes:
    return struct.pack("<H", size) + buffer[2:]


# --- real files ---


def test_real_file_names():
    assert read_injury(FIXTURE_DIR).names == INJURY_NAMES


@pytest.mark.parametrize(
    ("injury", "name"),
    # pyr.md section 6: checked against Denver's injury screen.
    [(20, "Sore knee"), (22, "Knee-cartilage injury"), (25, "Broken leg")],
)
def test_pyr_injury_bytes_name_the_screen_names(injury: int, name: str):
    assert read_injury(FIXTURE_DIR).names[injury] == name


def test_same_layout_reads_msg_dat():
    names = parse_injury(MSG.read_bytes()).names
    assert len(names) == 49
    assert names[0] == ""
    assert names[1].startswith("You can run Football by typing 'HIKE'")
    assert "\n" in names[1]
    assert names[-1] == (
        "Required 'gameXXYY.in' or 'gameXXYY.out' files are unavailable for update."
    )


def test_read_returns_injury_file_and_matches_parse():
    injury = read_injury(FIXTURE_DIR)
    assert isinstance(injury, InjuryFile)
    assert parse_injury((FIXTURE_DIR / "injury.dat").read_bytes()) == injury


def test_read_accepts_str_game_dir():
    assert read_injury(str(FIXTURE_DIR)) == read_injury(FIXTURE_DIR)


def test_missing_file_raises_oserror_for_built_path(tmp_path: Path):
    with pytest.raises(OSError) as info:
        read_injury(tmp_path)
    assert Path(info.value.filename) == tmp_path / "injury.dat"


# --- built files ---


def test_built_file_parses(make_injury):
    buffer = make_injury((b"Sore knee", b"", b"Broken leg"))
    assert parse_injury(buffer).names == ["Sore knee", "", "Broken leg"]


def test_one_string_file_parses(make_injury):
    # Size 5, group count 1, offset 4, then the NUL: the smallest valid file.
    buffer = make_injury((b"",))
    assert buffer == b"\x05\x00\x01\x00\x04\x00\x00"
    assert parse_injury(buffer).names == [""]


def test_accented_byte_reads(make_injury):
    buffer = make_injury((gametext.encode("Entorse é"),))
    assert parse_injury(buffer).names == ["Entorse é"]


def test_byte_outside_the_code_page_rejected(make_injury, monkeypatch):
    monkeypatch.setattr(gametext, "CODEC", "ascii")
    _rejects(
        make_injury((b"Mild concussion", b"Sore\xe9")),
        "String 1 at 0x18: Byte 0xe9 is not in the Windows ANSI code page.",
    )


# --- size ---


def test_empty_file_rejected():
    _rejects(b"", "Empty file.")


@pytest.mark.parametrize("size", [1, 3])
def test_file_shorter_than_header_rejected(make_injury, size: int):
    _rejects(
        make_injury()[:size], f"File is {size} bytes, shorter than the 4-byte header."
    )


@pytest.mark.parametrize("size", [557, 559])
def test_size_field_not_file_size_less_2_rejected(size: int):
    buffer = _with_size((FIXTURE_DIR / "injury.dat").read_bytes(), size)
    _rejects(buffer, f"Header size is {size}, expected 558, the file size less 2.")


def test_size_field_limit(make_injury):
    # One string: 4 (header) + 2 (offset) + the string + its NUL.
    largest = make_injury((b"A" * 65530,))
    assert len(largest) == 65537
    assert parse_injury(largest).names == ["A" * 65530]
    too_large = make_injury((b"A" * 65531,))
    assert len(too_large) == 65538
    _rejects(too_large, "Header size is 0, expected 65536, the file size less 2.")


# --- header ---


@pytest.mark.parametrize("groups", [0, 2, 0xFFFF])
def test_group_count_not_1_rejected(make_injury, groups: int):
    _rejects(make_injury(groups=groups), f"Header group count is {groups}, expected 1.")


def test_size_checked_before_group_count(make_injury):
    _rejects(
        make_injury(size=0, groups=2),
        "Header size is 0, expected 23, the file size less 2.",
    )


# --- offset table ---


@pytest.mark.parametrize("size", [4, 5])
def test_no_first_offset_rejected(make_injury, size: int):
    buffer = make_injury((), tail=b"\x00" * (size - 4))
    _rejects(
        buffer, f"File is {size} bytes, too short for the first string offset at 0x04."
    )


@pytest.mark.parametrize("first", [0, 2, 3, 5])
def test_first_offset_odd_or_below_4_rejected(make_injury, first: int):
    _rejects(
        make_injury((b"",), offsets=(first,)),
        f"First string offset is {first:#06x}; it must be even and at least 0x0004.",
    )


def test_offset_table_past_file_end_rejected(make_injury):
    buffer = make_injury((b"a",), offsets=(0x0010,))
    assert len(buffer) == 8
    _rejects(buffer, "Offset table ends at 0x12, past the file end at 0x8.")


@pytest.mark.parametrize(
    ("first", "message"),
    [
        # The table ends at the file end: no room for string 0.
        (0x0004, "String 0 at 0x6 has no NUL before the file end."),
        # One offset more: the table runs past it.
        (0x0006, "Offset table ends at 0x8, past the file end at 0x6."),
    ],
)
def test_offset_table_at_the_file_end(make_injury, first: int, message: str):
    buffer = make_injury((), offsets=(first,))
    assert len(buffer) == 6
    _rejects(buffer, message)


@pytest.mark.parametrize("offset", [0x000F, 0x0011])
def test_offset_not_after_previous_string_rejected(make_injury, offset: int):
    # String 0 starts at 0x08 and holds 10 bytes, so string 1 belongs at
    # 0x12, offset 0x0010.
    _rejects(
        make_injury((b"Sore knee", b""), offsets=(0x0006, offset)),
        f"String offset 1 at 0x6 is {offset:#06x}, expected 0x0010, right after "
        "string 0.",
    )


# --- strings ---


@pytest.mark.parametrize("last", [b"Sore knee", b""])
def test_string_without_nul_rejected(make_injury, last: bytes):
    # The last string's NUL dropped, the size field kept true.
    buffer = make_injury((b"Mild concussion", last))[:-1]
    _rejects(
        _with_size(buffer, len(buffer) - 2),
        "String 1 at 0x18 has no NUL before the file end.",
    )


@pytest.mark.parametrize(("count", "noun"), [(1, "byte"), (2, "bytes")])
def test_bytes_after_the_last_string_rejected(make_injury, count: int, noun: str):
    _rejects(
        make_injury(tail=b"\x00" * count),
        f"{count} {noun} after the last string, at 0x19.",
    )


# --- errors ---


def test_error_names_the_path_first():
    with pytest.raises(InvalidInjuryError, match=r"^injury\.dat: ") as exc:
        parse_injury(b"", "injury.dat")
    assert exc.value.path == Path("injury.dat")


def test_error_names_buffer_when_no_path_given():
    with pytest.raises(InvalidInjuryError) as exc:
        parse_injury(b"")
    assert str(exc.value) == "<buffer>: Empty file."
    assert exc.value.path == Path("<buffer>")
