"""The console's text: the division standings with each team's playoff
chance, as ESPN's Division tab shows them, and the league's rankings."""

from __future__ import annotations

from collections.abc import Container, Sequence
from fractions import Fraction
from typing import Literal, get_args

from athc.fbpro98_lge import Division, LgeFile, Team
from athc.fbpro98_standings import NoBracket, Standings
from athc.standings.race import Picture, TeamOutlook, chance_text
from athc.standings.records import Row, Split, rows_of

View = Literal["rankings"]
VIEWS: tuple[View, ...] = get_args(View)

# What the game's standings screen shows for a conference the file leaves
# unnamed, as PNFL's does.
_UNNAMED = ("AFC", "NFC")
ESPN_COLUMNS = (
    "W",
    "L",
    "T",
    "PCT",
    "HOME",
    "AWAY",
    "DIV",
    "CONF",
    "PF",
    "PA",
    "DIFF",
    "STRK",
)
"""ESPN's Division tab columns, after the team."""
PLAYOFF_COLUMN = "PLAYOFF %"
_SEP = "  "  # between columns

# One line of a view: its cells, or a plain string (a title or a blank line).
_Line = str | list[str]


def standings_lines(
    lge: LgeFile, standings: Standings, picture: Picture | NoBracket
) -> list[str]:
    """Each division in file order, a blank line between: its header row
    (`AFC EAST` and the columns), then its teams with ESPN's columns and
    `PLAYOFF %`, none without a bracket; every column aligned across them.
    A team's mark leads its name, as NFL.com writes it: `z-San Diego
    Chargers`."""
    rows = rows_of(lge)
    outlooks = outlooks_of(picture)
    columns = [*ESPN_COLUMNS, *([PLAYOFF_COLUMN] if outlooks else [])]
    lines: list[_Line] = []
    for name, conference in zip(conference_names(lge), lge.conferences, strict=True):
        for division in conference.divisions:
            if lines:
                lines.append("")
            lines.append([header(name, division), *columns])
            for team in division_order(standings, division, outlooks):
                outlook = outlooks.get(id(team))
                chance = [] if outlook is None else [chance_text(outlook)]
                mark = "" if outlook is None or outlook.mark is None else outlook.mark
                label = f"{mark}-{team.official_name}" if mark else team.official_name
                lines.append([label, *espn_cells(rows[id(team)]), *chance])
    return _aligned(lines, left={0})


def rankings_lines(lge: LgeFile, standings: Standings, league: str) -> list[str]:
    """`league` as the title, then the rankings, each place numbered from 1
    with its team's ESPN columns; a place not known yet shows its number
    only."""
    return _numbered(league, standings.known_rankings(), rows_of(lge))


def outlooks_of(picture: Picture | NoBracket) -> dict[int, TeamOutlook]:
    """Each team's outlook, keyed by `id(team)`; none without a bracket."""
    if isinstance(picture, NoBracket):
        return {}
    return {
        id(outlook.team): outlook
        for race in picture.conferences
        for outlook in race.outlooks
    }


def division_order(
    standings: Standings, division: Division, outlooks: dict[int, TeamOutlook]
) -> tuple[Team, ...]:
    """The division in standings order, a team that has clinched it on
    top."""
    teams = standings.division(division)
    clinched = {
        id(team)
        for team in teams
        if id(team) in outlooks and outlooks[id(team)].clinched_division
    }
    return (
        *(team for team in teams if id(team) in clinched),
        *(team for team in teams if id(team) not in clinched),
    )


def conference_names(lge: LgeFile) -> list[str]:
    """Each conference's name as the views show it: the file's, or `AFC` and
    `NFC`, as the game's standings screen shows them, for one it leaves
    unnamed."""
    return [
        conference.name or _UNNAMED[index]
        for index, conference in enumerate(lge.conferences)
    ]


def percentage(split: Split) -> str:
    """(W + T / 4) / games, a tie a quarter of a win as in the game, to three
    decimals, no leading zero below one: `.800`, `1.000`; `.000` before any
    game. A half rounds up, as ESPN prints it: 13-3 is `.813`."""
    games = split.wins + split.losses + split.ties
    if not games:
        return ".000"
    return three_places(Fraction(4 * split.wins + split.ties, 4 * games))


def three_places(share: Fraction) -> str:
    """A share from 0 to 1 to three decimals, no leading zero below one, a
    half rounded up: `.813`, `1.000`, `.000`."""
    # Exact, because a float's format rounds 13-3's .8125 down.
    thousandths = int(share * 1000 + Fraction(1, 2))
    return "1.000" if thousandths == 1000 else f".{thousandths:03d}"


def record(split: Split) -> str:
    """`2-1`, or `0-1-1` with ties."""
    text = f"{split.wins}-{split.losses}"
    return f"{text}-{split.ties}" if split.ties else text


def difference(points_for: int, points_against: int) -> str:
    """Points for minus points against, signed: `+23`, `-8`, `0`."""
    value = points_for - points_against
    return f"{value:+d}" if value else "0"


def _numbered(
    league: str, teams: Sequence[Team | None], rows: dict[int, Row]
) -> list[str]:
    """`league` as the title, then each place numbered from 1 with its team's
    ESPN columns; a place without a team shows its number only."""
    lines: list[_Line] = [league, ["", "", *ESPN_COLUMNS]]
    for number, team in enumerate(teams, 1):
        cells = (
            [team.official_name, *espn_cells(rows[id(team)])]
            if team is not None
            else [""] * (len(ESPN_COLUMNS) + 1)
        )
        lines.append([str(number), *cells])
    return _aligned(lines, left={1})


def espn_cells(row: Row) -> list[str]:
    """A team's ESPN columns, in `ESPN_COLUMNS` order."""
    overall = row.overall
    return [
        str(overall.wins),
        str(overall.losses),
        str(overall.ties),
        percentage(overall),
        record(row.home),
        record(row.away),
        record(row.division),
        record(row.conference),
        str(row.points_for),
        str(row.points_against),
        difference(row.points_for, row.points_against),
        row.streak,
    ]


def header(conference: str, division: Division) -> str:
    """`AFC EAST`: the conference and division names in capitals."""
    return " ".join(part for part in (conference, division.name) if part).upper()


def _aligned(lines: Sequence[_Line], left: Container[int]) -> list[str]:
    """Plain strings as they are; cell lines in columns as wide as their
    widest entry across every cell line, the columns in `left` left-aligned,
    the rest right-aligned."""
    tables = [line for line in lines if isinstance(line, list)]
    widths = [
        max(len(cells[column]) for cells in tables) for column in range(len(tables[0]))
    ]
    out: list[str] = []
    for line in lines:
        if isinstance(line, str):
            out.append(line)
            continue
        cells = [
            cell.ljust(width) if column in left else cell.rjust(width)
            for column, (cell, width) in enumerate(zip(line, widths, strict=True))
        ]
        out.append(_SEP.join(cells).rstrip())
    return out
