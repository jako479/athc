"""Binary layout constants for the FbPro98 injury.dat injury names format.

Used by the reader; the tests build files from the spec's own literals, so the
reader tests pin these. See docs/formats/injury.md for the full format.
"""

from struct import Struct

HEADER_SIZE = 4
OFFSETS_OFFSET = 0x04  # u16[n], the offset table
OFFSET_BASE = 0x02  # offsets count from here, past the size field
GROUP_COUNT = 1
MAX_SIZE = 0xFFFF  # the u16 size field: bytes after it

HEADER = Struct("<HH")  # size, group count
U16 = Struct("<H")
