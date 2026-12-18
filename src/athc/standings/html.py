"""The standings page, in the frame of ESPN's NFL standings: Standings,
Playoff, Expanded and Vs. Division tabs, the League, Conference and Division
groups and each tab's glossary; with two weeks left, a Playoff Picture tab
too, for the teams clinched and eliminated and the scenarios.
One self-contained HTML document; the tabs and groups switch with CSS
alone."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from html import escape

from athc.fbpro98_lge import Conference, LgeFile, Team
from athc.fbpro98_standings import NoBracket, Standings, StepName, TieBreak
from athc.standings.race import Mark, Picture, chance_text
from athc.standings.records import Split, rows_of
from athc.standings.scenarios import Names, Scenario, two_weeks_left
from athc.standings.views import (
    ESPN_COLUMNS,
    PLAYOFF_COLUMN,
    conference_names,
    division_order,
    espn_cells,
    outlooks_of,
    percentage,
    record,
    three_places,
)

# Each tab's columns in groups, a line before each group.
_STANDINGS = (ESPN_COLUMNS[:4], ESPN_COLUMNS[4:8], ESPN_COLUMNS[8:])
_PLAYOFF = (("W", "L", "T", "PCT"), ("DIV", "CONF"), ("SOS", "SOV"), ("REASON",))
_EXPANDED = (
    ("W", "L", "T", "PCT"),
    ("GRASS", "TURF"),
    ("INDOORS", "OUTDOORS"),
    ("OVERTIME",),
)

# What each column means, for the glossary.
_MEANINGS = {
    "W": "Wins",
    "L": "Losses",
    "T": "Ties",
    "PCT": "Winning Percentage",
    "HOME": "Home Record",
    "AWAY": "Away Record",
    "DIV": "Division Record",
    "CONF": "Conference Record",
    "PF": "Total Points For",
    "PA": "Total Points Against",
    "DIFF": "Point Differential",
    "STRK": "Current Streak",
    PLAYOFF_COLUMN: "Chance of Making the Playoffs",
    "SOS": "Strength of Schedule",
    "SOV": "Strength of Victory",
    "REASON": "Tie Break Used",
    "GRASS": "Record on Grass",
    "TURF": "Record on Turf",
    "INDOORS": "Record Indoors",
    "OUTDOORS": "Record Outdoors",
    "OVERTIME": "Record in Overtime Games",
}

# Each mark's meaning, in ESPN's order.
_MARKS: dict[Mark, str] = {
    "*": "Clinched Division and First-Round Bye",
    "z": "Clinched Division",
    "y": "Clinched Wild Card",
    "x": "Clinched Playoff Berth",
    "e": "Eliminated from Playoff Contention",
}

# What each tie-breaker compares, for REASON.
_STEPS: dict[StepName, str] = {
    "head_to_head": "head-to-head win percentage",
    "division_percentage": "best win percentage in division games",
    "conference_percentage": "best win percentage in conference games",
    "division_net_points": "best net points in division games",
    "net_points": "best net points in all games",
    "strength_of_schedule": "strength of schedule",
    "net_touchdowns": "best net touchdowns in all games",
    "coin_toss": "a coin toss",
}

# Each character's width in thousandths of the font size (Arial's metrics,
# close to the page's fonts), to size a column group from its text without
# a script: every column of a group gets the group's widest text, so the
# data of a group sits evenly spaced.
_GLYPHS = {
    **dict.fromkeys("0123456789", 556),
    **dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (
        667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833,
        722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611,
    ), strict=True)),
    " ": 278, "-": 333, ".": 278, "%": 889, "+": 584,
}  # fmt: skip
_OTHER_GLYPH = 600
_HEADER_SIZE = 11.5  # 11px, a little wider for the semibold weight
_CELL_SIZE = 12
_CELL_PADDING = 20  # 10px each side
# Columns of free text: as wide as the page allows, never sized from text.
_TEXT_COLUMNS = frozenset({"REASON"})

_TABS = (
    ("standings", "Standings"),
    ("playoff", "Playoff"),
    ("expanded", "Expanded"),
    ("vs", "Vs. Division"),
)
# Not ESPN's: after its four tabs, and only with two weeks left.
_PICTURE_TAB = ("picture", "Playoff Picture")
_GROUPS = (("league", "League"), ("conference", "Conference"), ("division", "Division"))

# ESPN's look: its font stack, header rows, shaded rows, the lines between
# column groups, the oval group buttons and the tab underline. Hidden radio
# buttons (`.pick`) switch the tabs and groups.
_STYLE = """\
<style>
body {
  font-family: "Benton Sans", "Segoe UI", "Helvetica Neue", Helvetica, Arial,
    sans-serif;
  color: #2b2c2d;
  max-width: 880px;
  margin: 16px;
}
.pick { position: absolute; opacity: 0; pointer-events: none; }
h1 {
  display: none;
  font-size: 20px; font-weight: 700; line-height: 26px; color: #444;
  margin: 0 0 8px;
}
.tabs { display: flex; border-bottom: 1px solid #dcdddf; margin-bottom: 16px; }
.tabs label {
  padding: 12px 12px 10px; font-size: 12px; font-weight: 600; color: #a5a6a7;
  border-bottom: 2px solid transparent; margin-bottom: -1px; cursor: pointer;
}
section, .group-league, .group-conference, .group-division { display: none; }
.pick-standings:checked ~ .for-standings,
.pick-playoff:checked ~ .for-playoff,
.pick-expanded:checked ~ .for-expanded,
.pick-vs:checked ~ .for-vs,
.pick-picture:checked ~ .for-picture,
.pick-standings:checked ~ .tab-standings,
.pick-playoff:checked ~ .tab-playoff,
.pick-expanded:checked ~ .tab-expanded,
.pick-vs:checked ~ .tab-vs,
.pick-picture:checked ~ .tab-picture,
.pick-league:checked ~ .group-league,
.pick-conference:checked ~ .group-conference,
.pick-division:checked ~ .group-division { display: block; }
.pick-standings:checked ~ .tabs .for-standings,
.pick-playoff:checked ~ .tabs .for-playoff,
.pick-expanded:checked ~ .tabs .for-expanded,
.pick-vs:checked ~ .tabs .for-vs,
.pick-picture:checked ~ .tabs .for-picture {
  color: #151617; border-bottom-color: #c00;
}
.buttons {
  display: inline-flex; margin-bottom: 16px;
  border: 1px solid rgba(0, 0, 0, 0.48); border-radius: 50px;
}
.buttons label {
  padding: 0 18px; font-size: 12px; font-weight: 600; line-height: 32px;
  color: rgba(0, 0, 0, 0.72); border-radius: 50px; cursor: pointer;
}
.pick-league:checked ~ .buttons .for-league,
.pick-conference:checked ~ .buttons .for-conference,
.pick-division:checked ~ .buttons .for-division { background: #121212; color: #fff; }
.pick-standings:focus-visible ~ .tabs .for-standings,
.pick-playoff:focus-visible ~ .tabs .for-playoff,
.pick-expanded:focus-visible ~ .tabs .for-expanded,
.pick-vs:focus-visible ~ .tabs .for-vs,
.pick-picture:focus-visible ~ .tabs .for-picture,
.pick-league:focus-visible ~ .buttons .for-league,
.pick-conference:focus-visible ~ .buttons .for-conference,
.pick-division:focus-visible ~ .buttons .for-division { outline: 2px solid #06c; }
table { border-collapse: collapse; margin-bottom: 24px; font-size: 12px; }
th {
  padding: 8px 10px; font-size: 11px; font-weight: 600; line-height: 12px;
  color: #000; text-align: right; white-space: nowrap;
  border-top: 1px solid #ccc; border-bottom: 1px solid #ccc;
}
td {
  padding: 8px 10px; line-height: 14px; color: #444; text-align: right;
  white-space: nowrap;
}
th.team { font-size: 12px; }
.team {
  padding-left: 8px; text-align: left; color: #000; border-right: 1px solid #ccc;
}
.sep { border-left: 1px solid #e1e2e3; }
.reason { padding-left: 8px; text-align: left; white-space: normal; }
tr.alt { background: rgba(0, 0, 0, 0.04); }
tr.gap td { height: 24px; padding: 0; }
sup { margin-right: 4px; font-size: 9px; line-height: 0; color: #6c6d6f; }
.seed { display: inline-block; min-width: 20px; color: #6c6d6f; }
.picture { font-size: 12px; line-height: 16px; }
.picture h2 { font-size: 14px; font-weight: 600; margin: 20px 0 4px; }
.picture h2:first-child { margin-top: 0; }
.picture h3 { font-size: 12px; font-weight: 600; margin: 12px 0 2px; }
.picture h4 { font-size: 12px; font-weight: 600; margin: 8px 0 0; }
.picture p { margin: 0; }
.picture b { font-weight: 600; }
.picture ul, .picture ol { margin: 0 0 2px; padding-left: 36px; }
.scenario p { padding-left: 16px; }
.glossary { margin-top: 24px; padding-top: 8px; border-top: 1px solid #dcdddf; }
.glossary h3 {
  margin: 0; padding: 6px 0 5px; font-size: 11px; font-weight: 600;
  line-height: 12px; color: #000; text-transform: uppercase;
}
.glossary ul {
  margin: 0; padding: 0; list-style: none; columns: 3; font-size: 11px;
  line-height: 12px; color: #666;
}
.glossary li { padding: 6px 0 5px; }
.glossary b { margin-right: 4px; font-weight: 600; color: #000; }
.glossary sup { margin-right: 0; }
</style>"""

type _Cells = Callable[[Team], list[str]]
"""A team's cells for one tab, in its columns' order."""


def page(
    league: str,
    lge: LgeFile,
    standings: Standings,
    picture: Picture | NoBracket,
    scenarios: tuple[tuple[Scenario, ...], ...],
) -> str:
    """The page as one self-contained HTML5 document, `\\n` line ends.
    Without a bracket, no marks or chances, and its reason heads the Playoff
    tab. The Playoff Picture tab, last, only with two weeks left."""
    view = _View(league, lge, standings, picture)
    headings = {
        "standings": f"{league} Standings {lge.season}",
        "playoff": f"{league} Playoff Standings {lge.season}",
        "expanded": f"{league} Expanded Standings {lge.season}",
        "vs": f"{league} Vs. Division Standings {lge.season}",
    }
    tabs = _TABS
    picture_tab: list[str] = []
    if isinstance(picture, Picture) and two_weeks_left(lge):
        tabs = (*_TABS, _PICTURE_TAB)
        headings["picture"] = f"{league} Playoff Picture {lge.season}"
        picture_tab = view.picture_tab(picture, scenarios)
    lines = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{_text(headings['standings'])}</title>",
        _STYLE,
        "</head>",
        "<body>",
        *_picks("tab", "tab", tabs, "standings"),
        *(
            f'<h1 class="for-{key}">{_text(heading)}</h1>'
            for key, heading in headings.items()
        ),
        '<nav class="tabs">',
        *(
            f'<label for="tab-{key}" class="for-{key}">{name}</label>'
            for key, name in tabs
        ),
        "</nav>",
        *view.standings_tab(),
        *view.playoff_tab(),
        *view.expanded_tab(),
        *view.vs_division_tab(),
        *picture_tab,
        "</body>",
        "</html>",
        "",
    ]
    return "\n".join(lines)


class _View:
    """The page's tabs, from the league's rows, standings and playoff
    picture."""

    def __init__(
        self,
        league: str,
        lge: LgeFile,
        standings: Standings,
        picture: Picture | NoBracket,
    ) -> None:
        self._league = league
        self._lge = lge
        self._standings = standings
        self._picture = picture
        self._rows = rows_of(lge)
        self._outlooks = outlooks_of(picture)
        self._labels = conference_names(lge)
        self._names = Names(lge)
        # The Vs. Division columns, one group a conference, and what each is.
        self._vs_groups: list[tuple[str, ...]] = []
        self._meanings = dict(_MEANINGS)
        for label, conference in zip(self._labels, lge.conferences, strict=True):
            columns = _division_columns(label, conference)
            self._vs_groups.append(tuple(column for column, _ in columns))
            self._meanings |= {column: f"Record vs {full}" for column, full in columns}

    def standings_tab(self) -> list[str]:
        playoff = ((PLAYOFF_COLUMN,),) if self._outlooks else ()
        outlooks = self._outlooks

        def cells(team: Team) -> list[str]:
            found = espn_cells(self._rows[id(team)])
            if outlooks:
                found.append(chance_text(outlooks[id(team)]))
            return found

        return self._grouped("standings", (*_STANDINGS, *playoff), cells)

    def expanded_tab(self) -> list[str]:
        def cells(team: Team) -> list[str]:
            row = self._rows[id(team)]
            return [
                *espn_cells(row)[:4],
                record(row.grass),
                record(row.turf),
                record(row.indoors),
                record(row.outdoors),
                _record_or_dash(row.overtime),
            ]

        return self._grouped("expanded", _EXPANDED, cells)

    def vs_division_tab(self) -> list[str]:
        """W, L, T, PCT, then the record against each division, AFC's
        divisions first, a line before each conference's."""

        def cells(team: Team) -> list[str]:
            row = self._rows[id(team)]
            return [
                *espn_cells(row)[:4],
                *(_record_or_dash(split) for split in row.vs_divisions),
            ]

        groups = (_EXPANDED[0], *self._vs_groups)
        return self._grouped("vs", groups, cells)

    def playoff_tab(self) -> list[str]:
        """Per conference its teams in conference standings order, numbered."""
        lines = ['<section class="tab-playoff">']
        if isinstance(self._picture, NoBracket):
            lines.append(f"<p>{_text(self._picture.reason)}</p>")
        sections: list[tuple[str, list[str]]] = []
        every: list[list[str]] = []
        for label, conference in zip(self._labels, self._lge.conferences, strict=True):
            reasons = self._standings.seed_reasons(conference)
            body: list[str] = []
            ranked = self._standings.conference(conference)
            for seed, team in enumerate(ranked, 1):
                cells = self._playoff_cells(team, reasons.get(id(team)))
                every.append(cells)
                body.append(self._team_row(team, cells, _PLAYOFF, seed=seed))
            sections.append((label, body))
        lines += _table(sections, _PLAYOFF, _widths(_PLAYOFF, every))
        lines += [*self._glossary(_PLAYOFF), "</section>"]
        return lines

    def picture_tab(
        self, picture: Picture, scenarios: tuple[tuple[Scenario, ...], ...]
    ) -> list[str]:
        """The Playoff Picture tab: per conference the teams clinched and
        eliminated, then the scenarios."""
        return [
            '<section class="tab-picture">',
            *self._picture_lines(picture, scenarios),
            "</section>",
        ]

    def _grouped(
        self, tab: str, groups: Sequence[Sequence[str]], cells: _Cells
    ) -> list[str]:
        """A tab with the League, Conference and Division buttons, Division
        shown first: every team by record; each conference's teams by
        record; each division in standings order, a team that has clinched
        it on top."""
        lge = self._lge
        standings = self._standings
        # One set of widths for the tab, so switching groups keeps them.
        widths = _widths(groups, [cells(team) for team in lge.teams])
        lines = [
            f'<section class="tab-{tab}">',
            *_picks(f"{tab}-group", tab, _GROUPS, "division"),
            '<div class="buttons">',
            *(
                f'<label for="{tab}-{key}" class="for-{key}">{name}</label>'
                for key, name in _GROUPS
            ),
            "</div>",
            '<div class="group-league">',
            *self._teams_table(
                [(self._league, standings.by_record(lge.teams))], groups, cells, widths
            ),
            "</div>",
            '<div class="group-conference">',
        ]
        by_conference = [
            (
                label,
                standings.by_record(
                    team for division in conference.divisions for team in division.teams
                ),
            )
            for label, conference in zip(self._labels, lge.conferences, strict=True)
        ]
        lines += self._teams_table(by_conference, groups, cells, widths)
        lines += ["</div>", '<div class="group-division">']
        by_division = [
            (
                " ".join(part for part in (label, division.name) if part),
                division_order(standings, division, self._outlooks),
            )
            for label, conference in zip(self._labels, lge.conferences, strict=True)
            for division in conference.divisions
        ]
        lines += self._teams_table(by_division, groups, cells, widths)
        lines += ["</div>", *self._glossary(groups), "</section>"]
        return lines

    def _teams_table(
        self,
        sections: Sequence[tuple[str, Sequence[Team]]],
        groups: Sequence[Sequence[str]],
        cells: _Cells,
        widths: Sequence[int | None],
    ) -> list[str]:
        """One table for the whole group, so every section's columns line
        up: a header row per section, then its teams."""
        return _table(
            [
                (head, [self._team_row(team, cells(team), groups) for team in teams])
                for head, teams in sections
            ],
            groups,
            widths,
        )

    def _team_row(
        self,
        team: Team,
        cells: Sequence[str],
        groups: Sequence[Sequence[str]],
        *,
        seed: int | None = None,
    ) -> str:
        """The team, its seed and mark before its name, then its cells: a
        row's cells, which `_table` puts in a row."""
        number = "" if seed is None else f'<span class="seed">{seed}</span>'
        outlook = self._outlooks.get(id(team))
        mark = (
            ""
            if outlook is None or outlook.mark is None
            else f"<sup>{outlook.mark}</sup>"
        )
        name = f'<td class="team">{number}{mark}{_text(team.official_name)}</td>'
        values = "".join(
            f"<td{_class(column, groups)}>{_text(cell)}</td>"
            for column, cell in zip(_flat(groups), cells, strict=True)
        )
        return f"{name}{values}"

    def _playoff_cells(self, team: Team, reason: TieBreak | None) -> list[str]:
        row = self._rows[id(team)]
        overall = row.overall
        return [
            str(overall.wins),
            str(overall.losses),
            str(overall.ties),
            percentage(overall),
            record(row.division),
            record(row.conference),
            three_places(row.sos),
            three_places(row.sov),
            "--" if reason is None else self._reason(reason),
        ]

    def _reason(self, reason: TieBreak) -> str:
        """`Wins tie break over A, B and C based on head-to-head win
        percentage.`"""
        over = [self._names.of(team) for team in reason.over]
        teams = over[0] if len(over) == 1 else f"{', '.join(over[:-1])} and {over[-1]}"
        return f"Wins tie break over {teams} based on {_STEPS[reason.step]}."

    def _picture_lines(
        self, picture: Picture, scenarios: tuple[tuple[Scenario, ...], ...]
    ) -> list[str]:
        """Per conference: the teams clinched and eliminated, in conference
        standings order, then the scenarios."""
        lines = ['<div class="picture">']
        found = scenarios or ((),) * len(picture.conferences)
        outlooks = self._outlooks
        for label, race, listed in zip(
            self._labels, picture.conferences, found, strict=True
        ):
            ranked = self._standings.conference(race.conference)
            clinched = [
                team for team in ranked if outlooks[id(team)].mark not in (None, "e")
            ]
            eliminated = [team for team in ranked if outlooks[id(team)].eliminated]
            lines += [
                f"<h2>{_text(label)}</h2>",
                f"<p><b>Clinched:</b> {self._list(clinched)}</p>",
                f"<p><b>Eliminated:</b> {self._list(eliminated)}</p>",
            ]
            if listed:
                lines.append("<h3>Scenarios</h3>")
                lines += [line for scenario in listed for line in _scenario(scenario)]
        lines.append("</div>")
        return lines

    def _list(self, teams: Sequence[Team]) -> str:
        """The teams on one line, commas between; `None yet.` with none."""
        if not teams:
            return "None yet."
        return _text(", ".join(self._names.of(team) for team in teams))

    def _glossary(self, groups: Sequence[Sequence[str]]) -> list[str]:
        """The tab's columns, then the marks the bracket can give: a bye mark
        only with byes, the wild card marks only with wild cards."""
        items = [
            f"<li><b>{_text(column)}:</b> {_text(self._meanings[column])}</li>"
            for column in _flat(groups)
        ]
        if isinstance(self._picture, Picture):
            bracket = self._picture.bracket
            wild_cards = any(
                bracket.places
                > sum(1 for division in conference.divisions if division.teams)
                for conference in self._lge.conferences
            )
            items += [
                f"<li><b><sup>{mark}</sup>:</b> {meaning}</li>"
                for mark, meaning in _MARKS.items()
                if (mark != "*" or bracket.byes)
                and (mark not in ("y", "x") or wild_cards)
            ]
        return [
            '<div class="glossary">',
            "<h3>Glossary</h3>",
            "<ul>",
            *items,
            "</ul>",
            "</div>",
        ]


def _picks(
    name: str, prefix: str, choices: Sequence[tuple[str, str]], first: str
) -> list[str]:
    """The hidden radio buttons a tab or group switch reads, `first` on."""
    return [
        f'<input type="radio" name="{name}" id="{prefix}-{key}" '
        f'class="pick pick-{key}"{" checked" if key == first else ""}>'
        for key, _ in choices
    ]


def _table(
    sections: Sequence[tuple[str, Sequence[str]]],
    groups: Sequence[Sequence[str]],
    widths: Sequence[int | None],
) -> list[str]:
    """One table sized to its content, never stretched: each column as wide
    as `widths` gives, each section a header row and its rows' cells, every
    second row shaded, a gap between sections."""
    columns = "".join(
        f"<th{_class(column, groups)}>{_text(column)}</th>" for column in _flat(groups)
    )
    span = 1 + len(_flat(groups))
    cols = "".join(
        "<col>" if width is None else f'<col style="width: {width}px">'
        for width in widths
    )
    lines = ["<table>", f"<colgroup><col>{cols}</colgroup>"]
    for index, (head, rows) in enumerate(sections):
        lines.append("<tbody>")
        if index:
            lines.append(f'<tr class="gap"><td colspan="{span}"></td></tr>')
        lines.append(
            f'<tr class="head"><th class="team">{_text(head)}</th>{columns}</tr>'
        )
        lines += [
            f'<tr class="alt">{row}</tr>' if number % 2 else f"<tr>{row}</tr>"
            for number, row in enumerate(rows)
        ]
        lines.append("</tbody>")
    return [*lines, "</table>"]


def _widths(
    groups: Sequence[Sequence[str]], rows: Sequence[Sequence[str]]
) -> list[int | None]:
    """Each column's width in pixels, in `groups`' column order: the widest
    header or cell of its group (the columns between two lines), plus the
    cells' padding, so a group's columns are evenly spaced and its first
    header sits as close to the line as any; None for free text."""
    columns = _flat(groups)
    widest = {
        column: max(
            _text_width(column, _HEADER_SIZE),
            *(_text_width(row[index], _CELL_SIZE) for row in rows),
        )
        for index, column in enumerate(columns)
    }
    size_of = {
        column: math.ceil(max(widest[member] for member in group)) + _CELL_PADDING
        for group in groups
        for column in group
    }
    return [None if column in _TEXT_COLUMNS else size_of[column] for column in columns]


def _text_width(text: str, size: float) -> float:
    """`text`'s width in pixels at font size `size`."""
    return sum(_GLYPHS.get(char, _OTHER_GLYPH) for char in text) * size / 1000


def _class(column: str, groups: Sequence[Sequence[str]]) -> str:
    """A group's first column draws the line before it; REASON is text."""
    names = [
        *(["sep"] if any(group[0] == column for group in groups) else []),
        *(["reason"] if column == "REASON" else []),
    ]
    return f' class="{" ".join(names)}"' if names else ""


def _flat(groups: Sequence[Sequence[str]]) -> list[str]:
    return [column for group in groups for column in group]


def _text(value: str) -> str:
    return escape(value, quote=False)


def _record_or_dash(split: Split) -> str:
    """A record; `--` with no game, as ESPN shows it."""
    return "--" if not (split.wins or split.losses or split.ties) else record(split)


def _division_columns(label: str, conference: Conference) -> list[tuple[str, str]]:
    """Each division's Vs. Division column and full name: `AFC E` for AFC
    East, as ESPN writes it; the whole division name where two divisions of
    the conference share a first letter."""
    initials = [division.name[:1].upper() for division in conference.divisions]
    columns: list[tuple[str, str]] = []
    for division, initial in zip(conference.divisions, initials, strict=True):
        full = " ".join(part for part in (label, division.name) if part)
        short = initial if initial and initials.count(initial) == 1 else division.name
        columns.append((" ".join(part for part in (label, short) if part), full))
    return columns


def _scenario(scenario: Scenario) -> list[str]:
    """The team's heading, then each condition indented under it, its lines
    indented once more."""
    lines = ['<div class="scenario">', f"<h4>{_text(scenario.heading)}</h4>"]
    for condition in scenario.conditions:
        lines.append(f"<p>{_text(condition.intro)}</p>")
        if condition.items:
            tag = "ol" if condition.numbered else "ul"
            lines.append(f"<{tag}>")
            lines += [f"<li>{_text(item)}</li>" for item in condition.items]
            lines.append(f"</{tag}>")
    return [*lines, "</div>"]
