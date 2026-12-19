"""The console's text: the division standings with each team's playoff
chance, as ESPN's Division tab shows them."""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction

from athc.fbpro98_lge import Division, LgeFile, Team
from athc.fbpro98_standings import NoBracket, Standings, wlt_percentage
from athc.standings.race import Picture, TeamOutlook, chance_text
from athc.standings.records import Row, Split, rows_of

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
PLAYOFF_MEANING = "Chance to make the {league} playoffs, according to FPI."
"""What a playoff chance column means, in ESPN's words; `{league}` where
ESPN writes NFL. The standings page and the power index page both say it."""
_SEP = "  "  # between columns

# One line of the text: its cells, or a plain string (a blank line).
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
    return _aligned(lines)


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
    """The record's W-L-T % to three decimals, no leading zero below one:
    `.800`, `1.000`; `.000` before any game. A half rounds up, as ESPN prints
    it: 13-3 is `.813`."""
    games = split.wins + split.losses + split.ties
    return three_places(wlt_percentage(split.wins, split.ties, games))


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


def _aligned(lines: Sequence[_Line]) -> list[str]:
    """Plain strings as they are; cell lines in columns as wide as their
    widest entry across every cell line, the first (the team) left-aligned,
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
            cell.ljust(width) if column == 0 else cell.rjust(width)
            for column, (cell, width) in enumerate(zip(line, widths, strict=True))
        ]
        out.append(_SEP.join(cells).rstrip())
    return out
