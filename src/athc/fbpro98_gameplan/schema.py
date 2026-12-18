"""Binary block schema for the FbPro98 .pln file format.

Defines the `struct.Struct` layouts and block identifiers (G95, J95, S98) shared
by the reader and writer. See docs/formats/pln.md for full .pln format documentation.
"""

from struct import Struct

DEFAULT_AUDIBLE = b"\x00\x01\x02\x03"

G95_HEADER = Struct("<4sI")
G95_AUDIBLE = Struct("<4s")
G95_OFFSETS_TABLE = Struct("<86H")
G95_PLAY_HEADER = Struct("<BBBB")
G95_STOCK_PLAY_BODY = Struct("<8sIH")
J95_HEADER = Struct("<4sI")
J95_PLAN_DATA = Struct("<BHHH")
S98_HEADER = Struct("<4sI")
S98_EXPECTED_DATA = b"STOCK98.MAP\x00"

ID_G95 = b"G95:"
ID_J95 = b"J95:"
ID_S98 = b"S98:"

# The game's stock special plays, (play_name, data_offset, data_size) in special
# category order. Every game plan carries this set, one per side; defense has
# no stock play in categories 11-12.
OFFENSE_STOCK_SPECIALS: tuple[tuple[str, int, int], ...] = (
    ("FGPAT", 8575, 305),
    ("KICKOFF", 8880, 491),
    ("PUNT", 9371, 407),
    ("ONSDKICK", 9778, 511),
    ("FKFGRUN", 10289, 345),
    ("FKFGPASS", 10634, 401),
    ("FKPNTRUN", 11035, 351),
    ("FKPNTPAS", 11386, 407),
    ("FREEKICK", 11793, 489),
    ("SQUIB", 12282, 483),
    ("RUNCLOCK", 12765, 333),
    ("STOPCLOK", 13098, 333),
)
DEFENSE_STOCK_SPECIALS: tuple[tuple[str, int, int], ...] = (
    ("FGPATD", 283496, 273),
    ("KICKRET", 283769, 399),
    ("PUNTRET", 284168, 387),
    ("ONSIDRET", 284555, 365),
    ("FKFGRUND", 284920, 291),
    ("FKFGPASD", 285211, 323),
    ("FKPNTRND", 285534, 337),
    ("FKPNTPSD", 285871, 327),
    ("FREERET", 286198, 399),
    ("SQUIBRET", 286597, 399),
)
