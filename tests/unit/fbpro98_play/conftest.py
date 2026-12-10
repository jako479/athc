"""Shared fixtures for fbpro98_play tests.

`make_ply` builds a valid .ply byte buffer; override one field to produce the
malformed buffers the reader error tests need (no real file can be "truncated
at exactly byte N" or carry a bad magic). `build_record` encodes one player
record, logic boxes included, for buffers whose players need logic. The
layout and codes below are the tests' own, from docs/formats/ply.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import accumulate
from struct import Struct

import pytest

from athc.fbpro98_play import LogicBox

# Section 1: the "P95:" id and the data size, the 11 u16 player offsets
# (relative to 0x0008), then the play, special and user category bytes.
ID_P95 = b"P95:"
PLY_HEADER = Struct("<4sI")
PLY_PLAYER_OFFSETS = Struct("<11H")
PLY_METADATA = Struct("<3B")
PLY_PLAYER_DATA_BASE = 0x0008
# Section 2: rank, role, position; a box list is a u16 count of boxes, each
# box x, y and a command count, each command a code, an argument count and
# the i16 arguments.
PLY_PLAYER_HEADER = Struct("<BBH")
PLY_BOX_COUNT = Struct("<H")
PLY_BOX = Struct("<hhH")
PLY_COMMAND = Struct("<BB")
PLY_ARGUMENT = Struct("<h")

# Section 2.5 command codes.
COMMAND_MOVE_TO = 0x02
COMMAND_TIMED_PASS = 0x06
COMMAND_CHECK_RECEIVERS = 0x08
COMMAND_RUN = 0x0C
# Section 4.1 position codes.
POSITION_G = 0x0010
POSITION_T = 0x0011
POSITION_C = 0x0012
POSITION_QB = 0x0020
POSITION_WR = 0x0080
POSITION_DT = 0x0101
POSITION_DE = 0x0102

_DEFAULT_PLAYER_HEADER = (1, 1, POSITION_QB)  # rank, type, position
_RECORDS_FILE_START = 0x0021  # right after the category bytes


def _encode_boxes(boxes: Sequence[LogicBox]) -> bytes:
    out = PLY_BOX_COUNT.pack(len(boxes))
    for box in boxes:
        out += PLY_BOX.pack(box.x, box.y, len(box.commands))
        for command in box.commands:
            out += PLY_COMMAND.pack(command.code, len(command.arguments))
            out += b"".join(PLY_ARGUMENT.pack(a) for a in command.arguments)
    return out


def build_record(
    position: int,
    *,
    rank: int = 1,
    player_type: int = 0,
    pre_snap: Sequence[LogicBox] = (),
    after_snap: Sequence[LogicBox] = (),
) -> bytes:
    """One player record: its header, then its pre-snap and after-snap box
    lists (empty lists by default)."""
    return (
        PLY_PLAYER_HEADER.pack(rank, player_type, position)
        + _encode_boxes(pre_snap)
        + _encode_boxes(after_snap)
    )


def build_ply(
    *,
    block_id: bytes = ID_P95,
    play_category: int = 0x01,
    special_category: int = 0x00,
    user_category: int = 0x01,
    player_records: Sequence[bytes] | None = None,
    player_offsets: tuple[int, ...] | None = None,
    stream_length: int | None = None,
) -> bytes:
    """Build a .ply buffer. Valid by default; 11 minimal player records (a
    header and two empty box lists each) sit immediately after the metadata,
    and the offsets point at them. `player_records` replaces those records with
    whole encoded ones."""
    if player_records is None:
        rank, player_type, position = _DEFAULT_PLAYER_HEADER
        player_records = [
            build_record(position, rank=rank, player_type=player_type)
        ] * 11
    records = b"".join(player_records)
    default_offsets = tuple(
        accumulate(
            (len(r) for r in player_records[:-1]),
            initial=_RECORDS_FILE_START - PLY_PLAYER_DATA_BASE,
        )
    )
    offsets = tuple(player_offsets) if player_offsets is not None else default_offsets
    body = (
        PLY_PLAYER_OFFSETS.pack(*offsets)
        + PLY_METADATA.pack(play_category, special_category, user_category)
        + records
    )
    size = len(body) if stream_length is None else stream_length
    return PLY_HEADER.pack(block_id, size) + body


@pytest.fixture
def make_ply():
    """Factory that builds a .ply byte buffer (see build_ply)."""
    return build_ply
