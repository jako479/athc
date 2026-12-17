"""Parse FbPro98 injury.dat into InjuryFile objects. See docs/formats/injury.md."""

from __future__ import annotations

from os import PathLike
from pathlib import Path

from athc import gametext
from athc.errors import FileFormatError
from athc.fbpro98_injury.model import InjuryFile
from athc.fbpro98_injury.schema import (
    GROUP_COUNT,
    HEADER,
    HEADER_SIZE,
    OFFSET_BASE,
    OFFSETS_OFFSET,
    U16,
)
from athc.plural import count_noun

StrPath = str | PathLike[str]

FILE_NAME = "injury.dat"


class InvalidInjuryError(FileFormatError):
    """Raised when an `injury.dat` file is structurally invalid."""


def read_injury(game_dir: StrPath) -> InjuryFile:
    """Read and parse the game's injury.dat from disk.

    Args:
        game_dir: The game folder; the file read is `<game_dir>/injury.dat`.

    Returns:
        Parsed InjuryFile.

    Raises:
        InvalidInjuryError: If the file is empty or shorter than its header;
            the size field is not the file size less 2; the group count is not
            1; the offset table is missing, starts at an odd offset or below
            the header, or runs past the file end; an offset is not right
            after the previous string; a string has no NUL or a byte the code
            page lacks; bytes follow the last string; or the names break a
            rule `InjuryFile.validate` checks.
        OSError: If the file cannot be opened or read.
    """
    file_path = Path(game_dir) / FILE_NAME
    return parse_injury(file_path.read_bytes(), file_path)


def parse_injury(buffer: bytes, path: StrPath = "<buffer>") -> InjuryFile:
    """Parse an injury.dat injury names file from raw bytes.

    Args:
        buffer: Full contents of an injury.dat file.
        path: Path used only in error messages. Defaults to "<buffer>" when
            parsing data that did not come from disk.

    Returns:
        Parsed InjuryFile.

    Raises:
        InvalidInjuryError: If the buffer is empty or shorter than its header;
            the size field is not the buffer size less 2; the group count is
            not 1; the offset table is missing, starts at an odd offset or
            below the header, or runs past the buffer end; an offset is not
            right after the previous string; a string has no NUL or a byte the
            code page lacks; bytes follow the last string; or the names break
            a rule `InjuryFile.validate` checks.
    """
    file_path = Path(path)
    if not buffer:
        raise InvalidInjuryError("Empty file.", file_path)
    if len(buffer) < HEADER_SIZE:
        raise InvalidInjuryError(
            f"File is {len(buffer)} bytes, shorter than the {HEADER_SIZE}-byte header.",
            file_path,
        )
    size, groups = HEADER.unpack_from(buffer)
    if size != len(buffer) - OFFSET_BASE:
        raise InvalidInjuryError(
            f"Header size is {size}, expected {len(buffer) - OFFSET_BASE}, the file "
            f"size less {OFFSET_BASE}.",
            file_path,
        )
    if groups != GROUP_COUNT:
        raise InvalidInjuryError(
            f"Header group count is {groups}, expected {GROUP_COUNT}.", file_path
        )
    offsets = _read_offsets(buffer, file_path)
    injury = InjuryFile(names=_read_strings(buffer, offsets, file_path))
    try:
        injury.validate()
    except ValueError as e:  # a model rule: the file is corrupt
        raise InvalidInjuryError(f"{e}.", file_path) from e
    return injury


def _read_offsets(buffer: bytes, path: Path) -> list[int]:
    """The offset table (spec section 3): its first offset is its own end,
    counted from OFFSET_BASE, so it gives the string count."""
    if len(buffer) < OFFSETS_OFFSET + U16.size:
        raise InvalidInjuryError(
            f"File is {len(buffer)} bytes, too short for the first string offset "
            f"at {OFFSETS_OFFSET:#04x}.",
            path,
        )
    (first,) = U16.unpack_from(buffer, OFFSETS_OFFSET)
    # Counted from OFFSET_BASE, the table starts at 2 and ends at 2 + 2n.
    start = OFFSETS_OFFSET - OFFSET_BASE
    smallest = start + U16.size
    if first < smallest or (first - start) % U16.size:
        raise InvalidInjuryError(
            f"First string offset is {first:#06x}; it must be even and at least "
            f"{smallest:#06x}.",
            path,
        )
    end = OFFSET_BASE + first
    if end > len(buffer):
        raise InvalidInjuryError(
            f"Offset table ends at {end:#x}, past the file end at {len(buffer):#x}.",
            path,
        )
    return [offset for (offset,) in U16.iter_unpack(buffer[OFFSETS_OFFSET:end])]


def _read_strings(buffer: bytes, offsets: list[int], path: Path) -> list[str]:
    """Each string in offset order (spec section 4): back to back, each right
    after the previous one's NUL, the last NUL the file's last byte."""
    names: list[str] = []
    position = OFFSET_BASE + offsets[0]
    for index, offset in enumerate(offsets):
        expected = position - OFFSET_BASE
        if offset != expected:
            raise InvalidInjuryError(
                f"String offset {index} at {OFFSETS_OFFSET + index * U16.size:#x} "
                f"is {offset:#06x}, expected {expected:#06x}, right after string "
                f"{index - 1}.",
                path,
            )
        nul = buffer.find(b"\x00", position)
        if nul == -1:
            raise InvalidInjuryError(
                f"String {index} at {position:#x} has no NUL before the file end.",
                path,
            )
        text = buffer[position:nul]
        try:
            names.append(gametext.decode(text))
        except UnicodeDecodeError as e:
            raise InvalidInjuryError(
                f"String {index} at {position:#x}: Byte {text[e.start]:#04x} is not "
                "in the Windows ANSI code page.",
                path,
            ) from None
        position = nul + 1
    if position < len(buffer):
        extra = len(buffer) - position
        raise InvalidInjuryError(
            f"{count_noun(extra, 'byte')} after the last string, at {position:#x}.",
            path,
        )
    return names
