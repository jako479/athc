"""List the colors in a league file (.lge): each team's pair, and its uniform colors.

Usage: uv run python tools/scorebug/league_colors.py "<file.lge>"
Reads only. The pair is the one to type into PNFL_COLORS in src/athc/scorebug/teams.py:
the primary is the dark jersey, the alternate the dark jersey's stripe or the next part
down the uniform. docs/design/scorebug-team-colors.md says when.
"""

import struct
import sys

PARTS = "helmet ltJersey jersey ltPants pants ltJerseyStripe stripe ltPantsStripe pantsStripe ltSock sock".split()
WHITE = (255, 255, 255)
# Where a team's other color is looked for on its dark uniform, in this order.
OTHER = ("stripe", "pants", "pantsStripe", "sock", "helmet")


def read_league(path):
    """Each team's 11 colors in a league file, by its nickname there, in small letters."""
    d = open(path, "rb").read()
    pos, found = 0, {}
    while pos + 8 <= len(d):
        size = struct.unpack_from("<I", d, pos + 4)[0]
        b = d[pos + 8 : pos + 8 + size]
        tag = d[pos : pos + 4]
        pos += 8 + size
        if tag != b"T03:":
            continue
        p = bytes(v ^ ((0x69 * b[0] + i - 1) & 255) for i, v in enumerate(b))
        c = {
            n: tuple(round(v * 255 / 63) for v in p[10 + 3 * i : 13 + 3 * i])
            for i, n in enumerate(PARTS)
        }
        nick = p[0x48 : 0x48 + 17].split(b"\0")[0].decode("latin1").lower()
        assert nick not in found, nick
        found[nick] = c
    return found


def other_color(c):
    """A team's second color and the part it is from.

    The stripe of the dark jersey; where that is white or the jersey's own color, the
    next part down the dark uniform that is neither, the helmet last. A team with no
    such part has white.
    """
    for part in OTHER:
        if c[part] not in (WHITE, c["jersey"]):
            return c[part], part
    part = next(part for part in OTHER if c[part] != c["jersey"])
    return c[part], part


teams = read_league(sys.argv[1])
for name, c in teams.items():
    alternate, part = other_color(c)
    print(f"{name:11} primary {c['jersey']!s:16} alternate {alternate!s:16} from {part}")
    print("           ", "  ".join(f"{n} {c[n]}" for n in PARTS))
print(len(teams), "teams")
