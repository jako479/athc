"""Read a c-tree Plus data file (.dat) as its header and raw records.

This is the database layer: it checks the header, walks the slots and skips
the deleted ones, and knows nothing of players, teams or what a value means.
See docs/formats/stats.md, sections 2, 3 and 6.
"""

from __future__ import annotations

from os import PathLike
from pathlib import Path

from athc.errors import FileFormatError
from athc.fbpro98_stats.ctree.model import DataFile, Header, Record
from athc.fbpro98_stats.ctree.schema import (
    DELETE_STACK_OFFSET,
    DELETED_MARK,
    ENTRIES_OFFSET,
    FILE_END_OFFSET,
    HEADER_SIZE,
    RECORD,
    RECORD_SIZE,
    RECORD_SIZE_OFFSET,
    SERIAL_NUMBER_OFFSET,
    U16,
    U32,
    USED_END_OFFSET,
)

StrPath = str | PathLike[str]


class InvalidDataFileError(FileFormatError):
    """Raised when a `.dat` is not a well-formed c-tree data file."""


def read_data_file(path: StrPath) -> DataFile:
    """Read and parse a .dat from disk.

    Raises:
        InvalidDataFileError: If the file is shorter than its header, a header
            field does not match the file, or a record's type and id repeat
            an earlier record's.
        OSError: If the file cannot be opened or read.
    """
    return parse_data_file(Path(path).read_bytes(), path)


def parse_data_file(buffer: bytes, path: StrPath = "<buffer>") -> DataFile:
    """Parse a .dat from raw bytes.

    Args:
        buffer: Full contents of a .dat file.
        path: Path used only in error messages. Defaults to "<buffer>" when
            parsing data that did not come from disk.

    Raises:
        InvalidDataFileError: As for `read_data_file`.
    """
    file_path = Path(path)
    if len(buffer) < HEADER_SIZE:
        raise InvalidDataFileError(
            f"File is {len(buffer)} bytes, shorter than the {HEADER_SIZE}-byte header.",
            file_path,
        )
    header = _header(buffer)
    _check_header(header, len(buffer), file_path)
    records = _records(buffer, header.used_end, file_path)
    if header.entries != len(records):
        raise InvalidDataFileError(
            f"Entries at {ENTRIES_OFFSET:#04x} is {header.entries}, "
            f"expected {len(records)}, the live slots.",
            file_path,
        )
    return DataFile(header, records)


def _header(buffer: bytes) -> Header:
    def u32(offset: int) -> int:
        return U32.unpack_from(buffer, offset)[0]

    return Header(
        file_end=u32(FILE_END_OFFSET),
        delete_stack=u32(DELETE_STACK_OFFSET),
        used_end=u32(USED_END_OFFSET),
        serial_number=u32(SERIAL_NUMBER_OFFSET),
        entries=u32(ENTRIES_OFFSET),
        record_size=U16.unpack_from(buffer, RECORD_SIZE_OFFSET)[0],
    )


def _check_header(header: Header, size: int, path: Path) -> None:
    if header.file_end != size - 1:
        raise InvalidDataFileError(
            f"File end at {FILE_END_OFFSET:#04x} is {header.file_end}, "
            f"expected {size - 1}, the file size less one.",
            path,
        )
    if header.record_size != RECORD_SIZE:
        raise InvalidDataFileError(
            f"Record size at {RECORD_SIZE_OFFSET:#04x} is {header.record_size}, "
            f"expected {RECORD_SIZE}.",
            path,
        )
    # Used end is the last byte of the last slot, so an empty file's is the
    # header's last byte.
    label = f"Used end at {USED_END_OFFSET:#04x} is {header.used_end}"
    if header.used_end < HEADER_SIZE - 1:
        raise InvalidDataFileError(
            f"{label}, below the header's last byte ({HEADER_SIZE - 1}).", path
        )
    if (header.used_end - (HEADER_SIZE - 1)) % RECORD_SIZE:
        raise InvalidDataFileError(
            f"{label}, not the end of a whole {RECORD_SIZE}-byte slot.", path
        )
    if header.used_end > header.file_end:
        raise InvalidDataFileError(
            f"{label}, past the file end ({header.file_end}).", path
        )


def _records(buffer: bytes, used_end: int, path: Path) -> tuple[Record, ...]:
    records: list[Record] = []
    # Where each (type, id) was seen.
    seen: dict[tuple[int, int], int] = {}
    for offset in range(HEADER_SIZE, used_end + 1, RECORD_SIZE):
        if buffer[offset] == DELETED_MARK:
            continue
        type_, id_, *values = RECORD.unpack_from(buffer, offset)
        if (type_, id_) in seen:
            raise InvalidDataFileError(
                f"Record at {offset:#x}: Type {type_}, id {id_} repeats "
                f"the record at {seen[type_, id_]:#x}.",
                path,
            )
        seen[type_, id_] = offset
        records.append(Record(offset, type_, id_, tuple(values)))
    return tuple(records)
