"""Tests for athc.fbpro98_gameplan.writer.

Written files are checked byte by byte against the real offense.pln and
defense.pln, split at the docs/formats/pln.md offsets by the tests' own
layout below; nothing is read back with the library.
"""

from __future__ import annotations

import copy
import shutil
from dataclasses import dataclass
from pathlib import Path
from struct import Struct

import pytest

from athc.fbpro98_gameplan import (
    CustomPlayRef,
    GamePlan,
    PlayRef,
    StockPlayRef,
    build_gameplan,
    read_gameplan,
    write_gameplan,
)
from tests.unit.fbpro98_gameplan.conftest import (
    DEFENSE_PATH,
    OFFENSE_PATH,
    both_sides,
)

# pln.md section 2: the G95 size at 0x0004, the audible at 0x0008, then 86
# offsets (relative to 0x000C) and the play records from 0x00B8. Sections 4
# and 5: J95 and S98 follow G95 back to back.
G95_ID_AND_AUDIBLE = (b"G95:", b"\x00\x01\x02\x03")
OFFSETS = Struct("<86H")
OFFSETS_START = 0x000C
RECORDS_START = 0x00B8
FIRST_OFFSET = RECORDS_START - OFFSETS_START  # 0xAC
J95 = Struct("<4sIBHHH")  # id, size 7, profile type, custom, stock, special
S98 = b"S98:\x0c\x00\x00\x00STOCK98.MAP\x00"
NORMAL_SLOTS = 64
# Section 3.1: categories 0x01-0x0A have a custom slot; the clock plays don't.
CUSTOM_SPECIAL_CATEGORIES = range(1, 11)

# The J95 counts the game saved (profile type, custom, stock, special) and the
# file's size parity (section 6: offense even, defense odd).
SAVED_J95 = {OFFENSE_PATH: (1, 60, 0, 6), DEFENSE_PATH: (0, 50, 0, 9)}
PARITY = {OFFENSE_PATH: 0, DEFENSE_PATH: 1}

# A stock play in a normal slot: offense Run Right, as the game writes stock records.
STOCK_NORMAL = StockPlayRef(
    play_name="RUNRIGHT",
    data_offset=1,
    data_size=2,
    play_category=1,
    special_category=0,
    user_category=1,
)
# Its record (section 2.3): stock flag 1, categories 0x01 / 0x00 / 0x01, the
# NUL-padded 8-byte name, the u32 data offset and the u16 data size.
STOCK_NORMAL_RECORD = (
    b"\x01\x01\x00\x01" + b"RUNRIGHT" + b"\x01\x00\x00\x00" + b"\x02\x00"
)


@dataclass(frozen=True, slots=True)
class _Pln:
    """A .pln split by hand at the pln.md offsets."""

    offsets: tuple[int, ...]
    records: bytes
    j95: bytes
    s98: bytes
    pad: bytes

    @property
    def normal_size(self) -> int:
        """Bytes of normal play records: the specials follow them."""
        specials = [offset for offset in self.offsets[NORMAL_SLOTS:] if offset]
        return min(specials) - FIRST_OFFSET

    def record(self, slot: int) -> bytes:
        """The record of a filled `slot`: records are packed in slot order, so
        it runs to the next filled slot's record or to the end of G95."""
        start = self.offsets[slot]
        assert start, f"slot {slot} is empty"
        later = [offset for offset in self.offsets[slot + 1 :] if offset]
        end = later[0] if later else FIRST_OFFSET + len(self.records)
        return self.records[start - FIRST_OFFSET : end - FIRST_OFFSET]


def _split(buf: bytes) -> _Pln:
    assert (buf[0:4], buf[8:12]) == G95_ID_AND_AUDIBLE
    g95_end = 8 + int.from_bytes(buf[4:8], "little")
    return _Pln(
        offsets=OFFSETS.unpack_from(buf, OFFSETS_START),
        records=buf[RECORDS_START:g95_end],
        j95=buf[g95_end : g95_end + J95.size],
        s98=buf[g95_end + J95.size : g95_end + J95.size + len(S98)],
        pad=buf[g95_end + J95.size + len(S98) :],
    )


def _record(name: str) -> bytes:
    """_make_play's record: custom, categories 0x03 / 0x00 / 0x03, then the
    NUL-terminated filename (pln.md section 2.3)."""
    return b"\x00\x03\x00\x03" + f"plays\\Offense\\PSR\\{name}.ply\x00".encode()


def _assert_written(
    written: bytes,
    pln_path: Path,
    normal_offsets: tuple[int, ...],
    normal_records: bytes,
    j95: tuple[int, int, int, int],
) -> None:
    """The new normal slots and records, the file's special records unchanged
    after them, the new J95 counts, the file's S98, and the side's parity."""
    original = pln_path.read_bytes()
    new, old = _split(written), _split(original)
    assert new.offsets[:NORMAL_SLOTS] == normal_offsets
    assert new.records[: len(normal_records)] == normal_records
    assert new.records[len(normal_records) :] == old.records[old.normal_size :]
    moved = len(normal_records) - old.normal_size
    assert new.offsets[NORMAL_SLOTS:] == tuple(
        offset + moved if offset else 0 for offset in old.offsets[NORMAL_SLOTS:]
    )
    assert old.j95 == J95.pack(b"J95:", 7, *SAVED_J95[pln_path])
    assert new.j95 == J95.pack(b"J95:", 7, *j95)
    assert new.s98 == old.s98 == S98
    assert len(written) % 2 == PARITY[pln_path]
    assert new.pad in (b"", b"\x00")


def _copy_fixture(src: Path, tmp_path: Path) -> Path:
    dest = tmp_path / src.name
    shutil.copy2(src, dest)
    return dest


def _make_play(name: str) -> CustomPlayRef:
    """An offense play saved as Pass Short Right (0x03), in that folder."""
    return CustomPlayRef(
        filename=f"plays\\Offense\\PSR\\{name}.ply",
        play_category=3,
        special_category=0,
        user_category=3,
    )


def _make_special(category: int) -> CustomPlayRef:
    """An offense custom special play of `category`."""
    return CustomPlayRef(
        filename=f"plays\\Special\\SPEC{category:02d}.ply",
        play_category=1,
        special_category=category,
        user_category=1,
    )


def _with_normals(original: GamePlan, plays: list[PlayRef | None]) -> GamePlan:
    """A copy of `original` with `plays` in the first normal slots and the rest
    empty."""
    edited = copy.deepcopy(original)
    edited.normal_plays = plays + [None] * (NORMAL_SLOTS - len(plays))
    return edited


# ---------- round trips ----------


@both_sides
def test_build_gameplan_reproduces_the_file(pln_path: Path) -> None:
    assert build_gameplan(read_gameplan(pln_path)) == pln_path.read_bytes()


@both_sides
def test_write_gameplan_round_trips_byte_identical(
    pln_path: Path, tmp_path: Path
) -> None:
    copy_path = _copy_fixture(pln_path, tmp_path)
    write_gameplan(read_gameplan(copy_path), copy_path)
    assert copy_path.read_bytes() == pln_path.read_bytes()


def test_write_leaves_no_temp_file(tmp_path: Path) -> None:
    folder = tmp_path / "out"
    folder.mkdir()
    copy_path = _copy_fixture(OFFENSE_PATH, folder)
    write_gameplan(read_gameplan(copy_path), copy_path)
    assert [p.name for p in folder.iterdir()] == [copy_path.name]


def test_special_plays_survive_a_normal_plays_write(tmp_path: Path) -> None:
    """The special records, stock data offsets and sizes included, are
    offense.pln's own bytes, moved to follow the one new normal record."""
    copy_path = _copy_fixture(OFFENSE_PATH, tmp_path)
    edited = _with_normals(read_gameplan(copy_path), [_make_play("TEST01")])
    write_gameplan(edited, copy_path)
    _assert_written(
        copy_path.read_bytes(),
        OFFENSE_PATH,
        normal_offsets=(FIRST_OFFSET, *(0,) * 63),
        normal_records=_record("TEST01"),
        j95=(1, 1, 0, 6),
    )


# ---------- validation before packing ----------


def test_build_refuses_an_invalid_plan() -> None:
    plan = read_gameplan(OFFENSE_PATH)
    plan.normal_plays[0] = _make_special(1)
    with pytest.raises(ValueError, match="Normal slot 0 contains a special play"):
        build_gameplan(plan)


def test_write_refuses_an_invalid_plan_and_writes_nothing(tmp_path: Path) -> None:
    plan = read_gameplan(OFFENSE_PATH)
    plan.normal_plays[0] = _make_special(1)
    target = tmp_path / "bad.pln"
    with pytest.raises(ValueError):
        write_gameplan(plan, target)
    assert not target.exists()


# ---------- normal slots ----------


def test_empty_slots_produce_zero_offsets() -> None:
    original = read_gameplan(OFFENSE_PATH)
    edited = _with_normals(original, [None, _make_play("TEST01"), None])
    # Slot 1's record is the first one, at 0x00B8.
    _assert_written(
        build_gameplan(edited),
        OFFENSE_PATH,
        normal_offsets=(0, FIRST_OFFSET, *(0,) * 62),
        normal_records=_record("TEST01"),
        j95=(1, 1, 0, 6),
    )


def test_fewer_than_64_pads_remaining_empty() -> None:
    original = read_gameplan(OFFENSE_PATH)
    entries: list[PlayRef | None] = [_make_play(f"PLAY{i:02d}") for i in range(3)]
    # Each record is 33 bytes: the 4-byte record header, then a 28-character
    # filename and its NUL.
    _assert_written(
        build_gameplan(_with_normals(original, entries)),
        OFFENSE_PATH,
        normal_offsets=(0xAC, 0xCD, 0xEE, *(0,) * 61),
        normal_records=_record("PLAY00") + _record("PLAY01") + _record("PLAY02"),
        j95=(1, 3, 0, 6),
    )


def test_all_64_slots_filled() -> None:
    original = read_gameplan(OFFENSE_PATH)
    entries: list[PlayRef | None] = [_make_play(f"PLAY{i:02d}") for i in range(64)]
    _assert_written(
        build_gameplan(_with_normals(original, entries)),
        OFFENSE_PATH,
        normal_offsets=tuple(FIRST_OFFSET + 33 * slot for slot in range(64)),
        normal_records=b"".join(_record(f"PLAY{i:02d}") for i in range(64)),
        j95=(1, 64, 0, 6),
    )


def test_accented_filename_written_in_the_code_page() -> None:
    original = read_gameplan(OFFENSE_PATH)
    edited = _with_normals(original, [_make_play("É")])
    data = build_gameplan(edited)
    assert "plays\\Offense\\PSR\\É.ply".encode("mbcs") + b"\x00" in data


def test_accented_stock_play_name_written_in_the_code_page() -> None:
    original = read_gameplan(OFFENSE_PATH)
    stock = copy.copy(STOCK_NORMAL)
    stock.play_name = "ÉLAN"
    edited = _with_normals(original, [stock])
    data = build_gameplan(edited)
    assert "ÉLAN".encode("mbcs").ljust(8, b"\x00") in data


# ---------- J95 counts ----------


def test_j95_counts_follow_the_normal_plays() -> None:
    original = read_gameplan(OFFENSE_PATH)
    entries: list[PlayRef | None] = [_make_play(f"PLAY{i:02d}") for i in range(10)]
    # Offense, 10 custom plays; the stock (0) and special (6) counts stay
    # offense.pln's.
    _assert_written(
        build_gameplan(_with_normals(original, entries)),
        OFFENSE_PATH,
        normal_offsets=(
            *(FIRST_OFFSET + 33 * slot for slot in range(10)),
            *(0,) * 54,
        ),
        normal_records=b"".join(_record(f"PLAY{i:02d}") for i in range(10)),
        j95=(1, 10, 0, 6),
    )


def test_stock_play_in_a_normal_slot_counts_as_stock() -> None:
    original = read_gameplan(OFFENSE_PATH)
    _assert_written(
        build_gameplan(_with_normals(original, [STOCK_NORMAL])),
        OFFENSE_PATH,
        normal_offsets=(FIRST_OFFSET, *(0,) * 63),
        normal_records=STOCK_NORMAL_RECORD,
        j95=(1, 0, 1, 6),
    )


def test_custom_special_plays_set_the_j95_special_count() -> None:
    original = read_gameplan(OFFENSE_PATH)
    play = _make_special(5)
    edited = copy.deepcopy(original)
    for category in CUSTOM_SPECIAL_CATEGORIES:
        edited.special_plays[category - 1].custom = play if category == 5 else None
    new, old = _split(build_gameplan(edited)), _split(OFFENSE_PATH.read_bytes())
    # The normal slots are offense.pln's; then, in slot order (section 3.1),
    # only Fake FG Run's custom record (slot 72) and every stock record.
    custom = b"\x00\x01\x05\x01" + b"plays\\Special\\SPEC05.ply\x00"
    specials = {72: custom} | {
        slot: old.record(slot) for slot in (*range(65, 84, 2), 84, 85)
    }
    assert new.offsets[:NORMAL_SLOTS] == old.offsets[:NORMAL_SLOTS]
    assert new.records[: old.normal_size] == old.records[: old.normal_size]
    assert new.records[old.normal_size :] == b"".join(
        specials[slot] for slot in sorted(specials)
    )
    assert [slot for slot in range(64, 86) if new.offsets[slot]] == sorted(specials)
    assert {slot: new.record(slot) for slot in sorted(specials)} == specials
    assert new.j95 == J95.pack(b"J95:", 7, 1, 60, 0, 1)
    assert new.s98 == S98


# ---------- file size parity ----------


@both_sides
def test_build_pads_to_the_side_parity(pln_path: Path) -> None:
    # Emptying the normal slots changes the length; the pad restores the parity.
    profile_type, _, _, specials = SAVED_J95[pln_path]
    _assert_written(
        build_gameplan(_with_normals(read_gameplan(pln_path), [])),
        pln_path,
        normal_offsets=(0,) * NORMAL_SLOTS,
        normal_records=b"",
        j95=(profile_type, 0, 0, specials),
    )
