"""The Football Power Index page, after ESPN's: an FPI tab and a Projections
tab, each one table of every team, a note and a glossary. One self-contained
HTML document, built on the standings page's frame
(`athc.standings.frame`). Every column sorts on a click: each cell carries
its exact value, and the frame's inline script orders the rows by it."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction

from athc.fbpro98_lge import LgeFile, Team
from athc.fbpro98_standings import wlt_percentage
from athc.fpi.power import PowerRow
from athc.fpi.projections import Projection, Projections
from athc.standings.frame import (
    SORT_RULES,
    SORT_SCRIPT,
    document,
    flat,
    glossary,
    glossary_item,
    sort_attributes,
    style,
    tab_bar,
    table,
    team_row,
    text,
)
from athc.standings.records import Split
from athc.standings.views import PLAYOFF_MEANING

_TABS = (("fpi", "FPI"), ("projections", "Projections"))
# Each tab's tables are as wide as their columns.
_WIDTHS = (("fpi", None), ("projections", None))
# The FPI tab's number columns are one width, so none stands apart: what its
# longest heading, REM SOS, needs (46 pixels) with 9 pixels a side, not the
# frame's 10.
_COLUMN_RULES = (
    ".tab-fpi tr.head th:not(.team), .tab-fpi td:not(.team) {",
    "  width: 46px; padding-left: 9px; padding-right: 9px;",
    "}",
    # Projections' too, 94 pixels: what its longest heading, MAKE CONF%,
    # needs.
    ".tab-projections :is(tr.head th, td):not(.team) { width: 74px; }",
    # W-L-T is one width on both tabs, 81 pixels: a record as wide as the
    # widest one (36) with as much room before it as the FPI column leaves
    # before its numbers (36), and 9 pixels a side. Last, so it wins.
    ".tab-fpi :is(tr.head th, td):nth-child(2),",
    ".tab-projections :is(tr.head th, td):nth-child(2) {",
    "  width: 63px; padding-left: 9px; padding-right: 9px;",
    "}",
)

# The team column's head on both tabs.
_TEAM = "TEAM"
# The FPI tab's columns in groups, a line before each group, and the name
# ESPN's header row gives each group.
_POWER = (("W-L-T",), ("FPI", "RK", "TREND", "OFF", "DEF"), ("SOS", "REM SOS"))
_POWER_NAMES = ("", "POWER INDEX", "RANKS")
_RECORD = ("W-L-T", "PROJ W-L")
# The columns a first click sorts lowest first: the names A to Z and the
# ranks from 1. Every other column starts with its highest.
_LOWEST_FIRST = frozenset({_TEAM, "RK", "SOS", "REM SOS"})

# What each column means, for the glossary and the header's tooltip: ESPN's
# own wording and capitals wherever it holds here, `{league}` where ESPN
# writes NFL. Its W-L-T line ("Won Games") and its PROJ W-L line's part on
# conference championship games and uneven game counts do not hold.
_MEANINGS = {
    "W-L-T": "Wins, losses and ties.",
    "FPI": (
        "Football Power Index that measures team's true strength on net points "
        "scale; expected point margin vs average opponent on neutral field."
    ),
    "RK": "Football Power Index rank vs all {league} teams.",
    "TREND": "FPI Rank change from previous week.",
    "OFF": (
        "Offensive component of FPI. Offensive contribution to expected point "
        "margin vs average opponent on neutral field."
    ),
    "DEF": (
        "Defensive component of FPI. Defensive contribution to expected point "
        "margin vs average opponent on neutral field."
    ),
    "SOS": (
        "Rank among all {league} teams of games already played schedule "
        "strength, from perspective of an average {league} team. 1 is the hardest."
    ),
    "REM SOS": (
        "Rank among all {league} teams of remaining schedule strength, from "
        "perspective of an average team. 1 is the hardest."
    ),
    "PROJ W-L": (
        "Projected overall W-L, accounting for results to date and FPI-based "
        "projections for remaining scheduled games."
    ),
    "PLAYOFF%": PLAYOFF_MEANING,
    "WIN DIV%": "Chance to win the division, according to FPI.",
    "MAKE DIV%": "Chance to make the division playoffs, according to FPI.",
    "MAKE CONF%": (
        "Chance to make the conference championship game, according to FPI."
    ),
    "MAKE SB%": "Chance to make the Super Bowl, according to FPI.",
    "WIN SB%": "Chance to win the Super Bowl, according to FPI.",
}
# A round ESPN has no name for: `MAKE RD 2%`.
_ROUND_MEANING = "Chance to make round {number} of the playoffs, according to FPI."

_NOTE = (
    "FPI is each team's strength in points against an average team, from "
    "FiveThirtyEight's Elo ratings of the games played. Projections come from "
    "10,000 seasons played out with those ratings, the results so far and the "
    "games left."
)

# This page's own rules: the header row naming the column groups; the
# frame's for sorting; TREND's colors (ESPN's green and red); the note.
_RULES = (
    "tr.groups th { text-align: center; }",
    *SORT_RULES,
    ".up { color: #094; }",
    ".down { color: #d00; }",
    ".same { color: #6c6d6f; }",
    ".note { margin: 0; font-size: 11px; line-height: 16px; color: #6c6d6f; }",
)
_STYLE = style(_WIDTHS, groups=False, table_rules=_COLUMN_RULES, extra=_RULES)

type _Cell = tuple[str, str | None]
"""One cell: its HTML, and the value it sorts by; None for a cell with no
value, which sorts last."""


def page(
    league: str,
    lge: LgeFile,
    power: Sequence[PowerRow],
    projections: Projections,
) -> str:
    """The page as one self-contained HTML5 document, `\\n` line ends.
    Without a bracket the Projections tab has only the records, and the
    reason heads it."""
    heading = f"{league} Football Power Index {lge.season}"
    ranked = sorted(power, key=lambda row: row.rank)
    meanings = _meanings(league, projections.round_names)
    body = [
        *tab_bar(_TABS, dict.fromkeys((key for key, _ in _TABS), heading), "fpi"),
        *_power_tab(ranked, meanings),
        *_projections_tab(ranked, projections, meanings),
        SORT_SCRIPT,
    ]
    return document(heading, _STYLE, body)


def _meanings(league: str, round_names: Sequence[str]) -> dict[str, str]:
    """What each column of the page means, the league named where ESPN names
    the NFL; a round column ESPN does not have by its number."""
    meanings = {
        column: meaning.replace("{league}", league)
        for column, meaning in _MEANINGS.items()
    }
    for name in round_names:
        meanings.setdefault(
            f"MAKE {name}%",
            _ROUND_MEANING.replace("{number}", name.removeprefix("RD ")),
        )
    return meanings


def _power_tab(ranked: Sequence[PowerRow], meanings: Mapping[str, str]) -> list[str]:
    """The FPI tab: the teams in rank order, which is FPI, highest first."""
    rows = [
        _row(
            row.team,
            [
                _record(row.record),
                (_decimal(row.fpi), _number(row.fpi)),
                (str(row.rank), str(row.rank)),
                _trend(row.trend),
                (_decimal(row.offense), _number(row.offense)),
                (_decimal(row.defense), _number(row.defense)),
                _rank(row.sos),
                _rank(row.remaining_sos),
            ],
            _POWER,
        )
        for row in ranked
    ]
    return [
        '<section class="tab-fpi">',
        *table(
            [(_TEAM, rows)],
            _POWER,
            _POWER_NAMES,
            titles=meanings,
            attributes=_sortable(_POWER, "FPI"),
        ),
        *_footer(_POWER, meanings),
        "</section>",
    ]


def _projections_tab(
    ranked: Sequence[PowerRow], projections: Projections, meanings: Mapping[str, str]
) -> list[str]:
    """The Projections tab: the teams by projected wins, most first, level
    teams in rank order."""
    rounds = [f"MAKE {name}%" for name in projections.round_names]
    lines = ['<section class="tab-projections">']
    if projections.no_bracket is None:
        groups = (_RECORD, ("PLAYOFF%", "WIN DIV%", *rounds, "WIN SB%"))
    else:
        groups = (_RECORD,)
        lines.append(f"<p>{text(projections.no_bracket)}</p>")
    power = {id(row.team): row for row in ranked}
    # Rounded far past what shows: wins that are level but were added up in
    # another order differ in a float's last digit, and must stay level.
    ordered = sorted(
        projections.rows,
        key=lambda row: (-round(row.wins, 9), power[id(row.team)].rank),
    )
    rows = [
        _row(
            row.team,
            [
                _record(power[id(row.team)].record),
                (f"{row.wins:.1f}-{row.losses:.1f}", _number(row.wins)),
                *_shares(row),
            ],
            groups,
        )
        for row in ordered
    ]
    return [
        *lines,
        *table(
            [(_TEAM, rows)],
            groups,
            titles=meanings,
            attributes=_sortable(groups, "PROJ W-L"),
        ),
        *_footer(groups, meanings),
        "</section>",
    ]


def _sortable(groups: Sequence[Sequence[str]], opened: str) -> dict[str, str]:
    """Each header's attributes, the team's too: every column sorts."""
    return sort_attributes(
        (_TEAM, *flat(groups)), lowest_first=_LOWEST_FIRST, opened=opened
    )


def _row(team: Team, cells: Sequence[_Cell], groups: Sequence[Sequence[str]]) -> str:
    """A team's row: its name, which sorts as text, then its cells, each
    with the value it sorts by."""
    return team_row(
        text(team.official_name),
        [shown for shown, _ in cells],
        groups,
        ["" if value is None else f' data-sort="{value}"' for _, value in cells],
        title=team.official_name,
    )


def _shares(row: Projection) -> list[_Cell]:
    """A team's chance columns; none without a bracket."""
    if row.playoff is None or row.division is None or row.champion is None:
        return []
    return [
        (_percent(share), _number(float(share)))
        for share in (row.playoff, row.division, *row.rounds, row.champion)
    ]


def _footer(groups: Sequence[Sequence[str]], meanings: Mapping[str, str]) -> list[str]:
    """Under a tab's table: the note, then the glossary of its columns."""
    return [
        f'<p class="note">{text(_NOTE)}</p>',
        *glossary([glossary_item(column, meanings[column]) for column in flat(groups)]),
    ]


def _number(value: float) -> str:
    """A value to sort by: six decimals, far past the one a cell shows."""
    return f"{value:.6f}"


def _record(split: Split) -> _Cell:
    """`13-1-0`: always three numbers. It sorts by its W-L-T %."""
    games = split.wins + split.losses + split.ties
    return (
        f"{split.wins}-{split.losses}-{split.ties}",
        _number(float(wlt_percentage(split.wins, split.ties, games))),
    )


def _decimal(value: float) -> str:
    """One decimal; a value that rounds to zero is `0.0`, never `-0.0`."""
    shown = f"{value:.1f}"
    return "0.0" if shown == "-0.0" else shown


def _rank(rank: int | None) -> _Cell:
    """A rank; `--`, with no value, for none."""
    return ("--", None) if rank is None else (str(rank), str(rank))


def _trend(trend: int | None) -> _Cell:
    """Places moved since the week before: an arrow up in green, down in
    red; `--` in gray for none, or, with no value, with no week before."""
    if not trend:
        return ('<span class="same">--</span>', None if trend is None else "0")
    if trend > 0:
        return (f'<span class="up">&uarr;{trend}</span>', str(trend))
    return (f'<span class="down">&darr;{-trend}</span>', str(trend))


def _percent(share: Fraction) -> str:
    """A share as a percent with one decimal, a half rounded up: `37.2`,
    `100.0`, `0.0`."""
    # Exact, because a float's format rounds 37.25 down.
    tenths = int(share * 1000 + Fraction(1, 2))
    return f"{tenths // 10}.{tenths % 10}"
