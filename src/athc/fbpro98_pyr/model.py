"""In-memory data model for FbPro98 .pyr player files.

Every player the league knows, by id: names, position and group, years,
injury, height and weight, and both rating sets; plus the header fields and
the coding table a writer needs to put the file back. The model is mutable:
edit a field in place, then `PyrFile.validate()` checks every rule the spec
states.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from enum import IntEnum

from athc import gametext
from athc.fbpro98_pyr.schema import FIRST_ID, NAME_SIZE, UNKNOWN_SIZE

RATING_MAX = 99

GROUPS = frozenset({0, 10, 13, 14, 15, 16, 17, 18, 19})
"""The position groups the spec's table lists (docs/formats/pyr.md section 5).
A player's group is not checked against their position: a few PNFL and PCFL
players have a group that does not match, all of them players no roster or
free-agent pool holds any more (obsolete records), so the data is read as it
is."""

_U8_MAX = 0xFF
_U16_MAX = 0xFFFF


class Position(IntEnum):
    """A player's position, by the file's code (docs/formats/pyr.md section 5)."""

    QB = 0
    FB = 1
    HB = 2
    TE = 3
    WR = 4
    C = 5
    G = 6
    T = 7
    DE = 8
    DT = 9
    LB = 10
    CB = 11
    S = 12
    K = 13
    P = 14


@dataclass(slots=True)
class Ratings:
    """One set of the eight ratings, 0-99, in file order."""

    acceleration: int
    agility: int
    discipline: int
    endurance: int
    hands: int
    intelligence: int
    speed: int
    strength: int


@dataclass(slots=True)
class Injury:
    """A player's injury (docs/formats/pyr.md section 6). The injury and week
    stay after the player heals."""

    level: int
    """Injury level; 0 is healthy, 9999 career-ending."""

    injury: int
    """Injury type: index into `injury.dat`'s names."""

    week: int
    """Week injured - 1, as stored."""


@dataclass(slots=True)
class Player:
    """One player record, decoded."""

    id: int
    first_name: str
    last_name: str
    position: Position
    group: int
    """Position group; see `GROUPS`."""

    years: int
    """Years in the league."""

    injury: Injury
    height: int
    """Inches; 0 is not set."""

    weight: int
    """Pounds; 0 is not set."""

    potential: Ratings
    """Not shown in the game."""

    actual: Ratings
    """The ratings the game shows."""

    skin_color: int
    """Byte 0x36; named only in Sierra's notes, values unknown."""

    nfl_team: int
    """The real NFL team of a 1997 stock player, 1-30, or 31-37 on its
    rookies; 0xFF or 0 is none."""

    nfl_jersey: int
    """The real NFL jersey number of a 1997 stock player; 0xFF is none."""

    unknown: bytes
    """The three bytes at 0x39, as read."""


@dataclass(slots=True)
class PyrFile:
    """Full in-memory representation of a `.pyr` player file."""

    key: int
    """Header key: low byte start, high byte step; builds the coding table."""

    name: str
    """Header name: `SYNERGISTIC1` in stock files, empty in the PNFL's."""

    skin_color: int
    """The header's byte at 0x36: where a record keeps its skin color."""

    nfl_team: int
    """The header's byte at 0x37: where a record keeps its NFL team."""

    nfl_jersey: int
    """The header's byte at 0x38: where a record keeps its NFL jersey."""

    unknown: bytes
    """The header's three bytes at 0x39, as read."""

    coding_table: dict[int, int] = field(default_factory=dict)
    """Plain byte value -> the byte written to disk; the entries the file's ids
    reveal (all 256 with 256 or more players)."""

    players: dict[int, Player] = field(default_factory=dict)
    """By player id, in id order: record i is player 100 + i."""

    def validate(self) -> None:
        """Check every rule the spec states, so the file can be written back.

        Raises:
            ValueError: On the first rule broken, in file order; the message
                names the field, then says the rule as a sentence without its
                period (`player 100: years: Must be 0-255, got 256`).
        """
        _check_range("key", self.key, _U16_MAX)
        _check_text("name", self.name)
        _check_tail("", self)
        self._check_coding_table()
        expected = range(FIRST_ID, FIRST_ID + len(self.players))
        for index, key in enumerate(self.players):
            if key != expected[index]:
                raise ValueError(
                    f"players: Must be keyed {FIRST_ID}, {FIRST_ID + 1}, ... in "
                    f"order, got {key} at index {index}"
                )
        for key, player in self.players.items():
            if player.id != key:
                raise ValueError(f"players[{key}]: Holds player {player.id}")
            _check_player(player)

    def _check_coding_table(self) -> None:
        written_as: dict[int, int] = {}
        for plain, disk in self.coding_table.items():
            _check_range("coding_table key", plain, _U8_MAX)
            _check_range(f"coding_table[{plain:#04x}]", disk, _U8_MAX)
            if written_as.setdefault(disk, plain) != plain:
                raise ValueError(
                    f"coding_table: Plain {written_as[disk]:#04x} and "
                    f"{plain:#04x} are both written as {disk:#04x}"
                )


_RATING_NAMES = tuple(f.name for f in fields(Ratings))
_INJURY_LIMITS = (("level", _U16_MAX), ("injury", _U8_MAX), ("week", _U8_MAX))


def _check_player(player: Player) -> None:
    label = f"player {player.id}"
    _check_text(f"{label}: first_name", player.first_name)
    _check_text(f"{label}: last_name", player.last_name)
    try:
        Position(player.position)
    except ValueError:
        raise ValueError(
            f"{label}: position: Must be 0-{max(Position)}, got {player.position}"
        ) from None
    if player.group not in GROUPS:
        groups = ", ".join(str(group) for group in sorted(GROUPS))
        raise ValueError(f"{label}: group: Must be one of {groups}, got {player.group}")
    for name in ("potential", "actual"):
        ratings: Ratings = getattr(player, name)
        for rating in _RATING_NAMES:
            _check_range(
                f"{label}: {name}.{rating}", getattr(ratings, rating), RATING_MAX
            )
    _check_range(f"{label}: years", player.years, _U8_MAX)
    _check_range(f"{label}: height", player.height, _U8_MAX)
    _check_range(f"{label}: weight", player.weight, _U16_MAX)
    for name, limit in _INJURY_LIMITS:
        _check_range(f"{label}: injury.{name}", getattr(player.injury, name), limit)
    _check_tail(f"{label}: ", player)


def _check_tail(prefix: str, record: Player | PyrFile) -> None:
    """The last six bytes of a record, or of the header, which is laid out
    like one: three bytes, then the unknown bytes."""
    for name in ("skin_color", "nfl_team", "nfl_jersey"):
        _check_range(f"{prefix}{name}", getattr(record, name), _U8_MAX)
    if len(record.unknown) != UNKNOWN_SIZE:
        raise ValueError(
            f"{prefix}unknown: Must be {UNKNOWN_SIZE} bytes, got {len(record.unknown)}"
        )


def _check_range(location: str, value: int, limit: int) -> None:
    if not 0 <= value <= limit:
        raise ValueError(f"{location}: Must be 0-{limit}, got {value}")


def _check_text(location: str, text: str) -> None:
    try:
        size = len(gametext.encode(text))
    except UnicodeEncodeError:
        raise ValueError(f"{location}: Must be in the Windows ANSI code page") from None
    if size > NAME_SIZE:
        raise ValueError(f"{location}: Must be at most {NAME_SIZE} bytes, got {size}")
