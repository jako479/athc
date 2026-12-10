"""A c-tree data file in memory: its header and its live records, as the
file holds them. What a record's type, id or values mean is the football
layer's business.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Header:
    """The header fields the reader keeps and checks, by c-tree's names
    (docs/formats/stats.md, section 2)."""

    file_end: int
    """File size less one."""

    delete_stack: int
    """Offset of the last deleted slot; 0 when there is none."""

    used_end: int
    """Last byte of the last slot ever used; never decreases."""

    serial_number: int
    """Records ever added, re-adds included."""

    entries: int
    """Records in use."""

    record_size: int


@dataclass(frozen=True, slots=True)
class Record:
    """One live record: where its slot is, its key and its eight values."""

    offset: int
    """The slot's offset in the file."""

    type: int
    id: int
    values: tuple[int, ...]
    """The eight values, signed."""


@dataclass(frozen=True, slots=True)
class DataFile:
    """A whole .dat: the header and the live records in slot order."""

    header: Header
    records: tuple[Record, ...] = ()
