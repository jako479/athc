"""Shared fixtures for fbpro98_injury tests.

`build_injury` builds a valid file from its strings; override the size, the
group count or the offsets, or add bytes after the last string, to get the
malformed and edge buffers no real file holds. Offsets and sizes are the
spec's literals (docs/formats/injury.md), not the schema's, so the reader
tests pin the schema.
"""

from __future__ import annotations

import struct
from collections.abc import Sequence

import pytest


def build_injury(
    strings: Sequence[bytes] = (b"Mild concussion", b""),
    *,
    size: int | None = None,
    groups: int = 1,
    offsets: Sequence[int] | None = None,
    tail: bytes = b"",
) -> bytes:
    """A whole file (injury.md section 1): size, group count, the offsets,
    each string with its NUL, then `tail`. By default the offsets count from
    0x02, the first one 2 + 2n, and the size is the file size less 2, cut to
    16 bits as the field holds it."""
    if offsets is None:
        offsets = []
        start = 2 + 2 * len(strings)
        for text in strings:
            offsets.append(start)
            start += len(text) + 1
    body = (
        struct.pack(f"<{len(offsets)}H", *offsets)
        + b"".join(text + b"\x00" for text in strings)
        + tail
    )
    if size is None:
        size = (2 + len(body)) & 0xFFFF
    return struct.pack("<HH", size, groups) + body


@pytest.fixture
def make_injury():
    """Factory for a whole file (see build_injury)."""
    return build_injury
