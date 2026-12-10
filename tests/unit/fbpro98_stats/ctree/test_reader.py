"""Tests for athc.fbpro98_stats.ctree.reader.

Real fixtures in ../data/ (the 2047 PNFL season) pin the header fields and
the slot walk against the bytes; built bytes cover every check at its limit
and one past it. The layer knows no football, so types and ids are numbers
here, never categories or players.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from athc.fbpro98_stats.ctree import (
    DataFile,
    Header,
    InvalidDataFileError,
    Record,
    parse_data_file,
    read_data_file,
)

# The 2047 PNFL season: copies of PNFL.dat from 47PNFL1, 47PNFL9, 47PNFL16 and
# 47PNFL19 (after the Super Bowl). Expected values are the bytes at the spec's
# offsets (docs/formats/stats.md, sections 2 and 3).
DATA = Path(__file__).resolve().parents[1] / "data"
WEEK1 = "PNFL-after-week1"
WEEK9 = "PNFL-after-week9"
WEEK16 = "PNFL-after-week16"
SUPER_BOWL = "PNFL-after-super-bowl"

HEADER_SIZE = 140
SLOT = 20


def _data(league: str) -> DataFile:
    return read_data_file(DATA / f"{league}.dat")


def _reason(buffer: bytes) -> str:
    with pytest.raises(InvalidDataFileError) as info:
        parse_data_file(buffer)
    # The default path, so every raise site is seen to name the file.
    assert info.value.path == Path("<buffer>")
    return info.value.reason


# --- real files ---


@pytest.mark.parametrize(
    ("league", "header"),
    [
        (WEEK1, Header(327679, 0x42298, 325539, 480435, 14567, 20)),
        (WEEK9, Header(327679, 0x0, 325599, 497745, 16273, 20)),
        (WEEK16, Header(339967, 0x31178, 336259, 511944, 16802, 20)),
        (SUPER_BOWL, Header(339967, 0x1638C, 336259, 513006, 15038, 20)),
    ],
)
def test_header_fields(league: str, header: Header):
    assert _data(league).header == header


def test_read_returns_data_file_and_matches_parse():
    # Equality also checks the class: a dataclass equals only its own kind.
    data = _data(WEEK16)
    assert parse_data_file((DATA / f"{WEEK16}.dat").read_bytes()) == data


def test_read_accepts_str_path():
    assert read_data_file(str(DATA / f"{WEEK16}.dat")) == _data(WEEK16)


@pytest.mark.parametrize(
    ("league", "count", "last"),
    # Entries at 0x18, and the last slot whose first byte is not 0xFF.
    [
        (WEEK1, 14567, 325520),
        (WEEK9, 16273, 325580),
        (WEEK16, 16802, 336240),
        (SUPER_BOWL, 15038, 336240),
    ],
)
def test_records_are_the_live_slots_in_slot_order(league: str, count: int, last: int):
    offsets = [record.offset for record in _data(league).records]
    assert len(offsets) == count
    assert offsets == sorted(set(offsets))
    assert all((offset - HEADER_SIZE) % SLOT == 0 for offset in offsets)
    # Every file's slot 0 is live.
    assert (offsets[0], offsets[-1]) == (HEADER_SIZE, last)


def test_first_record_of_week_16():
    # Slot 0 at 0x8c: type 73, id 1272, then the eight values at 0x90.
    assert _data(WEEK16).records[0] == Record(
        140, 73, 1272, (1, 67, 10784, 30100, 2473, 67, 10784, 30100)
    )


# --- the header ---


def test_header_alone_is_an_empty_data_file(make_dat):
    assert parse_data_file(make_dat()) == DataFile(Header(139, 0, 139, 0, 0, 20))


def test_shorter_than_the_header_rejected(make_dat):
    assert (
        _reason(make_dat()[:139])
        == "File is 139 bytes, shorter than the 140-byte header."
    )


@pytest.mark.parametrize("file_end", [138, 140])
def test_file_end_must_be_the_size_less_one(make_dat, file_end: int):
    assert (
        _reason(make_dat(file_end=file_end))
        == f"File end at 0x00 is {file_end}, expected 139, the file size less one."
    )


@pytest.mark.parametrize("record_size", [19, 21])
def test_record_size_must_be_20(make_dat, record_size: int):
    assert (
        _reason(make_dat(record_size=record_size))
        == f"Record size at 0x2c is {record_size}, expected 20."
    )


def test_used_end_below_the_header_rejected(make_dat):
    assert (
        _reason(make_dat(slots_end=138))
        == "Used end at 0x08 is 138, below the header's last byte (139)."
    )


def _two_slots(make_record) -> list[bytes]:
    return [make_record(2, 1, [1]), make_record(2, 2, [2])]


# The two slots `_two_slots` builds, read.
TWO_RECORDS = (
    Record(140, 2, 1, (1, 0, 0, 0, 0, 0, 0, 0)),
    Record(160, 2, 2, (2, 0, 0, 0, 0, 0, 0, 0)),
)


@pytest.mark.parametrize("used_end", [139 + 39, 139 + 41])
def test_used_end_not_whole_slots_rejected(make_dat, make_record, used_end: int):
    # The tail keeps 139 + 41 inside the file, so only the slot size is wrong.
    buffer = make_dat(_two_slots(make_record), slots_end=used_end, tail=bytes(20))
    assert (
        _reason(buffer)
        == f"Used end at 0x08 is {used_end}, not the end of a whole 20-byte slot."
    )


def test_used_end_at_whole_slots_accepted(make_dat, make_record):
    # No tail: the slots end at the file's last byte.
    buffer = make_dat(_two_slots(make_record), slots_end=139 + 40)
    assert parse_data_file(buffer).records == TWO_RECORDS


@pytest.mark.parametrize(
    ("tail", "file_end"),
    [
        pytest.param(bytes(19), 198, id="one byte past"),
        pytest.param(b"", 179, id="one slot past"),
    ],
)
def test_used_end_past_the_file_end_rejected(
    make_dat, make_record, tail: bytes, file_end: int
):
    buffer = make_dat(_two_slots(make_record), slots_end=139 + 60, tail=tail)
    assert (
        _reason(buffer) == f"Used end at 0x08 is 199, past the file end ({file_end})."
    )


@pytest.mark.parametrize("tail", [b"\xff" * 20, b"\x00" * 20])
def test_bytes_after_the_slots_ignored(make_dat, tail: bytes):
    assert parse_data_file(make_dat(tail=tail)) == DataFile(
        Header(159, 0, 139, 0, 0, 20)
    )


# --- the slots ---


def _live_deleted_live(make_record, make_deleted) -> list[bytes]:
    return [make_record(2, 1, [1]), make_deleted(), make_record(2, 2, [2])]


def test_deleted_slot_skipped(make_dat, make_record, make_deleted):
    buffer = make_dat(_live_deleted_live(make_record, make_deleted))
    assert parse_data_file(buffer) == DataFile(
        # The deleted slot at 160 tops the delete stack.
        Header(199, 160, 199, 2, 2, 20),
        (
            Record(140, 2, 1, (1, 0, 0, 0, 0, 0, 0, 0)),
            Record(180, 2, 2, (2, 0, 0, 0, 0, 0, 0, 0)),
        ),
    )


@pytest.mark.parametrize("entries", [3, 1])
def test_entries_must_match_live_slots(
    make_dat, make_record, make_deleted, entries: int
):
    buffer = make_dat(_live_deleted_live(make_record, make_deleted), records=entries)
    assert (
        _reason(buffer) == f"Entries at 0x18 is {entries}, expected 2, the live slots."
    )


def test_duplicate_record_rejected(make_dat, make_record):
    slots = [make_record(2, 1, [1]), make_record(2, 1, [2])]
    assert (
        _reason(make_dat(slots))
        == "Record at 0xa0: Type 2, id 1 repeats the record at 0x8c."
    )


@pytest.mark.parametrize(
    ("type_", "id_"),
    [pytest.param(2, 2, id="other id"), pytest.param(3, 1, id="other type")],
)
def test_other_id_or_other_type_is_another_record(
    make_dat, make_record, type_: int, id_: int
):
    # The key is the type and the id together.
    slots = [make_record(2, 1, [1]), make_record(type_, id_, [2])]
    assert parse_data_file(make_dat(slots)).records == (
        TWO_RECORDS[0],
        Record(160, type_, id_, (2, 0, 0, 0, 0, 0, 0, 0)),
    )


@pytest.mark.parametrize(
    ("stored", "value"), [(0xFFFF, -1), (0x8000, -32768), (0x7FFF, 32767)]
)
def test_values_are_signed(make_dat, make_record, stored: int, value: int):
    data = parse_data_file(make_dat([make_record(2, 1, [stored])]))
    assert data.records[0].values == (value, 0, 0, 0, 0, 0, 0, 0)


def test_all_eight_values_read_in_order(make_dat, make_record):
    data = parse_data_file(make_dat([make_record(2, 1, [1, 2, 3, 4, 5, 6, 7, 8])]))
    assert data.records[0].values == (1, 2, 3, 4, 5, 6, 7, 8)


@pytest.mark.parametrize("id_", [0, 65535])
def test_ids_at_both_ends_are_read(make_dat, make_record, id_: int):
    data = parse_data_file(make_dat([make_record(2, id_, [1])]))
    assert data.records == (Record(140, 2, id_, (1, 0, 0, 0, 0, 0, 0, 0)),)


@pytest.mark.parametrize("type_", [0, 65534])
def test_any_type_is_read(make_dat, make_record, type_: int):
    # The database layer knows no stats types. A type whose low byte is 0xFF
    # reads as a deleted slot, so 65534 is the highest type a slot can hold.
    data = parse_data_file(make_dat([make_record(type_, 1, [1])]))
    assert data.records == (Record(140, type_, 1, (1, 0, 0, 0, 0, 0, 0, 0)),)


# --- order and path ---


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        pytest.param(
            {"file_end": 158, "record_size": 21},
            "File end",
            id="file end, then record size",
        ),
        pytest.param(
            {"record_size": 21, "slots_end": 138},
            "Record size",
            id="record size, then used end",
        ),
        # 180 is one past the file end and not a whole slot.
        pytest.param({"slots_end": 180}, "whole", id="not whole, then past"),
        pytest.param({"slots_end": 178}, "Used end", id="used end, then the slot"),
        pytest.param({"records": 5}, "repeats", id="the slot, then entries"),
    ],
)
def test_first_problem_in_check_order_reported(
    make_dat, make_record, overrides: dict[str, int], reason: str
):
    # The second slot repeats the first, so each buffer has at least two
    # problems; a used end of 178 keeps both slots in the walk, so the repeat
    # is reachable.
    buffer = make_dat([make_record(2, 1, [1]), make_record(2, 1, [1])], **overrides)
    with pytest.raises(InvalidDataFileError, match=reason):
        parse_data_file(buffer)


def test_error_names_the_path_first(make_dat, tmp_path: Path):
    # Through `read`, so the path given is seen to reach the error.
    path = tmp_path / "league.dat"
    path.write_bytes(make_dat()[:139])
    with pytest.raises(InvalidDataFileError) as info:
        read_data_file(path)
    assert str(info.value) == (
        f"{path}: File is 139 bytes, shorter than the 140-byte header."
    )
    assert info.value.path == path
