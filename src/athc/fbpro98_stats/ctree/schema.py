"""Layout constants of a c-tree Plus data file (.dat): the header fields the
reader keeps and checks, the 20-byte record and the deleted mark. See
docs/formats/stats.md, sections 2, 3 and 6. Nothing here is football: the
block bases and categories are the football layer's.
"""

from struct import Struct

# The 128-byte c-tree header and the 12 bytes of fill before slot 0.
HEADER_SIZE = 140
RECORD_SIZE = 20

# Header fields, by c-tree's names.
FILE_END_OFFSET = 0x00  # u32: file size - 1
DELETE_STACK_OFFSET = 0x04  # u32: the last deleted slot; 0 when there is none
USED_END_OFFSET = 0x08  # u32: last byte of the last slot ever used
SERIAL_NUMBER_OFFSET = 0x14  # u32: records ever added
ENTRIES_OFFSET = 0x18  # u32: records in use
RECORD_SIZE_OFFSET = 0x2C  # u16
U32 = Struct("<I")
U16 = Struct("<H")

# A record: type, id, then the values, signed as the game shows them.
RECORD = Struct("<HH8h")
VALUES_PER_RECORD = 8

# A deleted slot's first byte; no type starts with it.
DELETED_MARK = 0xFF
