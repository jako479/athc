"""A team's injured players as rows, and the rows as an aligned table."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from athc.fbpro98_lge import RosterPlayer, Team
from athc.fbpro98_pyr import Player, Position
from athc.injuries.rules import healed, status

POSITION_ORDER: tuple[Position, ...] = (
    Position.QB,
    Position.HB,
    Position.FB,
    Position.WR,
    Position.TE,
    Position.C,
    Position.G,
    Position.T,
    Position.DT,
    Position.DE,
    Position.LB,
    Position.CB,
    Position.S,
    Position.K,
    Position.P,
)
"""The league's position order: the rows go in this order."""

UNKNOWN_INJURY = "Unknown"
"""The injury shown for a number with no name in `injury.dat`."""

NO_INJURIES = "No injured players."

_INJURED_RESERVE = "IF"

# The roster screen's status labels; only Assigned and Open Active players
# get a depth number.
_DEPTH_SLOTS = ("A", "O")

_HEADINGS = ("Name", "Pos", "Slot", "Score", "Injury", "Current", "After")
_POS_WIDTH = 4
_SLOT_WIDTH = 4
_SCORE_WIDTH = 5
_CURRENT_WIDTH = 7
_GAP = "  "


@dataclass(frozen=True, slots=True)
class Row:
    """One injured player, as the table shows them."""

    name: str
    """First and last name."""

    position: str
    """Position letters, plus the depth number on Assigned and Open Active
    (`WR1`)."""

    slot: str
    """`A`, `O`, `I` or `IF`, as the game's roster screen shows it."""

    score: int
    """Injury points."""

    injury: str
    """The injury's name."""

    current: str
    """Status now (`P-1`)."""

    after: str
    """Status after the next weekly healing."""


def player_name(player: Player) -> str:
    """First and last name, each without surrounding spaces, joined by one
    space; one alone when the other is empty."""
    parts = (player.first_name.strip(), player.last_name.strip())
    return " ".join(part for part in parts if part)


def name_width(players: Iterable[Player]) -> int:
    """The Name column's width: the longest name, at least the heading's."""
    longest = max((len(player_name(player)) for player in players), default=0)
    return max(longest, len("Name"))


def injured_rows(
    team: Team, players: Mapping[int, Player], injury_names: Sequence[str]
) -> list[Row]:
    """The team's injured players, any slot, in `POSITION_ORDER`, then in
    roster slot order: Assigned, Open Active, Open Inactive, Injured Reserve.

    Raises:
        KeyError: For a roster player id not in `players`.
    """
    roster = team.roster
    groups: tuple[tuple[str, list[RosterPlayer | None]], ...] = (
        ("A", roster.assigned),
        ("O", roster.open_active),
        ("I", roster.open_inactive),
        (_INJURED_RESERVE, roster.injured_reserve),
    )
    depth: Counter[Position] = Counter()
    found: list[tuple[Position, Row]] = []
    for slot, group in groups:
        for entry in group:
            if entry is None:
                continue
            player = players[entry.player_id]
            position = player.position.name
            if slot in _DEPTH_SLOTS:
                # Healthy players count too: the depth is the roster's.
                depth[player.position] += 1
                position += str(depth[player.position])
            points = player.injury.level
            if points <= 0:
                continue
            endurance = player.actual.endurance
            left = healed(points, endurance, injured_reserve=slot == _INJURED_RESERVE)
            row = Row(
                name=player_name(player),
                position=position,
                slot=slot,
                score=points,
                injury=_injury_name(player.injury.injury, injury_names),
                current=status(points, endurance),
                after=status(left, endurance),
            )
            found.append((player.position, row))
    found.sort(key=lambda item: POSITION_ORDER.index(item[0]))  # stable
    return [row for _, row in found]


def render(
    rows: Sequence[Row], *, name_width: int, injury_names: Sequence[str]
) -> list[str]:
    """The table: the headings, a dash line, then one line per row. The Name
    column is `name_width` wide; the Injury column fits every name in
    `injury_names`, so neither changes from team to team."""
    injury_width = max(len(name) for name in (*injury_names, "Injury", UNKNOWN_INJURY))
    widths = (
        name_width,
        _POS_WIDTH,
        _SLOT_WIDTH,
        _SCORE_WIDTH,
        injury_width,
        _CURRENT_WIDTH,
        len("After"),
    )
    lines = [
        _line(_HEADINGS, widths),
        _GAP.join("-" * width for width in widths),
    ]
    for row in rows:
        cells = (
            row.name,
            row.position,
            row.slot,
            f"{row.score:>{_SCORE_WIDTH}}",
            row.injury,
            row.current,
            row.after,
        )
        lines.append(_line(cells, widths))
    return lines


def _line(cells: Sequence[str], widths: Sequence[int]) -> str:
    # The last column is left unpadded, so no line ends in spaces.
    padded = [f"{cell:<{width}}" for cell, width in zip(cells, widths, strict=True)]
    padded[-1] = cells[-1]
    return _GAP.join(padded)


def _injury_name(number: int, names: Sequence[str]) -> str:
    """`names[number]`; `UNKNOWN_INJURY` past the list or for an empty name."""
    if number < len(names) and names[number]:
        return names[number]
    return UNKNOWN_INJURY
