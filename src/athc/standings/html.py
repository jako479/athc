"""The standings page, in the frame of ESPN's NFL standings: Standings,
Playoff, Expanded and Vs. Division tabs, the League, Conference and Division
groups and each tab's glossary; with two weeks left, a Playoff Picture tab
too, for the teams clinched and eliminated and the scenarios; once the
regular season is over, a Rankings tab, last, for the league's final order.
One self-contained HTML document, built on the frame the power index page
shares (`frame.py`). The columns ESPN's standings sort by sort on a click."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from athc.fbpro98_lge import Conference, LgeFile, Team
from athc.fbpro98_standings import (
    NoBracket,
    Standings,
    StepName,
    TieBreak,
    wlt_percentage,
)
from athc.standings.frame import (
    GROUPS,
    SORT_RULES,
    SORT_SCRIPT,
    document,
    flat,
    glossary,
    glossary_item,
    picks,
    sort_attributes,
    style,
    tab_bar,
    table,
    team_row,
    text,
)
from athc.standings.race import Mark, Picture, TeamOutlook, chance_text
from athc.standings.records import Row, Split, rows_of
from athc.standings.scenarios import Names, Scenario, two_weeks_left
from athc.standings.views import (
    ESPN_COLUMNS,
    PLAYOFF_COLUMN,
    PLAYOFF_MEANING,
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
_PLAYOFF = (("W", "L", "T", "PCT"), ("DIV", "CONF", "SOS", "SOV"), ("REASON",))
_EXPANDED = (
    ("W", "L", "T", "PCT"),
    ("GRASS", "TURF", "INDOORS", "OUTDOORS"),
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
    PLAYOFF_COLUMN: PLAYOFF_MEANING,
    "SOS": "Strength of Schedule",
    "SOV": "Strength of Victory",
    "REASON": "Conference Tie Break Used",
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

_TABS = (
    ("standings", "Standings"),
    ("playoff", "Playoff"),
    ("expanded", "Expanded"),
    ("vs", "Vs. Division"),
)
# Not ESPN's: after its four tabs, and only with two weeks left.
_PICTURE_TAB = ("picture", "Playoff Picture")
# Not ESPN's: the last tab, and only once the regular season is over.
_RANKINGS_TAB = ("rankings", "Rankings")
# Each tab's key and its tables' width in pixels: none, as each table is as
# wide as its columns; the Playoff Picture tab has no table.
_WIDTHS = (
    ("standings", None),
    ("playoff", None),
    ("expanded", None),
    ("vs", None),
    ("picture", None),
    ("rankings", None),
)
# The Playoff Picture tab's own rules.
_PICTURE_RULES = (
    ".picture { font-size: 12px; line-height: 16px; }",
    ".picture h2 { font-size: 14px; font-weight: 600; margin: 20px 0 4px; }",
    ".picture h2:first-child { margin-top: 0; }",
    ".picture h3 { font-size: 12px; font-weight: 600; margin: 12px 0 2px; }",
    ".picture h4 { font-size: 12px; font-weight: 600; margin: 8px 0 0; }",
    ".picture p { margin: 0; }",
    ".picture b { font-weight: 600; }",
    ".picture ul, .picture ol { margin: 0 0 2px; padding-left: 36px; }",
    ".scenario p { padding-left: 16px; }",
)
# The Rankings table is the team column alone: no line after it.
_RANKINGS_RULES = (".tab-rankings .team { border-right: 0; }",)
# Each tab's number columns are one width, 50 pixels with the frame's padding:
# sized by their own text, like columns come out uneven (T narrower than W and
# L). A column whose heading needs more keeps what it needs. W, L and T, two
# digits at most, are 34. REASON, free text, takes what is left of Playoff's
# table and wraps where it must.
_NUMBER_RULES = (
    ":is(.tab-standings, .tab-playoff, .tab-expanded, .tab-vs) "
    ":is(tr.head th, td):not(.team, .reason) { width: 30px; }",
    ":is(.tab-standings, .tab-playoff, .tab-expanded, .tab-vs) "
    ":is(tr.head th, td):nth-child(-n+4):not(.team) { width: 14px; }",
)
_STYLE = style(
    _WIDTHS,
    groups=True,
    table_rules=(*_RANKINGS_RULES, *_NUMBER_RULES),
    extra=(*SORT_RULES, *_PICTURE_RULES),
)

# The columns ESPN's standings sort by, on every tab that has them but
# Playoff, and PLAYOFF %, which ESPN's do not have. A first click puts the
# best first: the fewest of these.
_SORTABLE = frozenset(
    {"W", "L", "T", "PCT", "PF", "PA", "DIFF", "STRK", PLAYOFF_COLUMN}
)
_FEWEST_FIRST = frozenset({"L", "PA"})
# ESPN's tables open sorted by PCT, highest first.
_OPENED = "PCT"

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
    tab. The Playoff Picture tab only with two weeks left; the Rankings tab,
    last, only once the regular season is over."""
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
        tabs = (*tabs, _PICTURE_TAB)
        headings["picture"] = f"{league} Playoff Picture {lge.season}"
        picture_tab = view.picture_tab(picture, scenarios)
    rankings_tab: list[str] = []
    if not lge.unplayed_regular_games:
        tabs = (*tabs, _RANKINGS_TAB)
        headings["rankings"] = f"{league} Rankings {lge.season}"
        rankings_tab = view.rankings_tab(standings.known_rankings())
    body = [
        *tab_bar(tabs, headings, "standings"),
        *view.standings_tab(),
        *view.playoff_tab(),
        *view.expanded_tab(),
        *view.vs_division_tab(),
        *picture_tab,
        *rankings_tab,
        SORT_SCRIPT,
    ]
    return document(headings["standings"], _STYLE, body)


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
        # PLAYOFF %'s line names the league, where ESPN's names the NFL.
        self._meanings = {
            column: meaning.replace("{league}", league)
            for column, meaning in _MEANINGS.items()
        }
        for label, conference in zip(self._labels, lge.conferences, strict=True):
            columns = _division_columns(label, conference)
            self._vs_groups.append(tuple(column for column, _ in columns))
            # ESPN's words: `vs. AFC East`.
            self._meanings |= {column: f"vs. {full}" for column, full in columns}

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
            lines.append(f"<p>{text(self._picture.reason)}</p>")
        sections: list[tuple[str, list[str]]] = []
        for label, conference in zip(self._labels, self._lge.conferences, strict=True):
            reasons = self._standings.seed_reasons(conference)
            body: list[str] = []
            ranked = self._standings.conference(conference)
            for seed, team in enumerate(ranked, 1):
                cells = self._playoff_cells(team, reasons.get(id(team)))
                body.append(self._team_row(team, cells, _PLAYOFF, seed=seed))
            sections.append((label, body))
        lines += table(sections, _PLAYOFF, titles=self._meanings)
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

    def rankings_tab(self, places: Sequence[Team | None]) -> list[str]:
        """The Rankings tab: every place numbered from 1, a decided place
        with its team's name, whole on hover as on every tab, a place still
        open with its number only."""
        rows = [
            f'<td class="team"><div class="cut"><span class="seed">{number}</span>'
            "</div></td>"
            if team is None
            else team_row(
                f'<span class="seed">{number}</span>{text(team.official_name)}',
                [],
                (),
                title=team.official_name,
            )
            for number, team in enumerate(places, 1)
        ]
        return [
            '<section class="tab-rankings">',
            *table([(self._league, rows)], ()),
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
        lines = [
            f'<section class="tab-{tab}">',
            *picks(f"{tab}-group", tab, GROUPS, "division"),
            '<div class="buttons">',
            *(
                f'<label for="{tab}-{key}" class="for-{key}">{name}</label>'
                for key, name in GROUPS
            ),
            "</div>",
            '<div class="group-league">',
            *self._teams_table(
                [(self._league, standings.by_record(lge.teams))], groups, cells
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
        lines += self._teams_table(by_conference, groups, cells)
        lines += ["</div>", '<div class="group-division">']
        by_division = [
            (
                " ".join(part for part in (label, division.name) if part),
                division_order(standings, division, self._outlooks),
            )
            for label, conference in zip(self._labels, lge.conferences, strict=True)
            for division in conference.divisions
        ]
        lines += self._teams_table(by_division, groups, cells)
        lines += ["</div>", *self._glossary(groups), "</section>"]
        return lines

    def _teams_table(
        self,
        sections: Sequence[tuple[str, Sequence[Team]]],
        groups: Sequence[Sequence[str]],
        cells: _Cells,
    ) -> list[str]:
        """One table for the whole group, so every section's columns line
        up: a header row per section, then its teams. Each column's header
        shows what its glossary line says, as a tooltip, and the columns
        ESPN's sort by sort."""
        sortable = [column for column in flat(groups) if column in _SORTABLE]
        return table(
            [
                (
                    head,
                    [
                        self._team_row(team, cells(team), groups, sorts=True)
                        for team in teams
                    ],
                )
                for head, teams in sections
            ],
            groups,
            titles=self._meanings,
            attributes=sort_attributes(
                sortable, lowest_first=_FEWEST_FIRST, opened=_OPENED
            ),
        )

    def _team_row(
        self,
        team: Team,
        cells: Sequence[str],
        groups: Sequence[Sequence[str]],
        *,
        seed: int | None = None,
        sorts: bool = False,
    ) -> str:
        """The team, its seed and mark before its name, then its cells: a
        row's cells, which `table` puts in a row. With `sorts`, each cell of
        a column ESPN's sort by carries the value it sorts by."""
        number = "" if seed is None else f'<span class="seed">{seed}</span>'
        outlook = self._outlooks.get(id(team))
        mark = (
            ""
            if outlook is None or outlook.mark is None
            else f"<sup>{outlook.mark}</sup>"
        )
        name = f"{number}{mark}{text(team.official_name)}"
        values = _sort_values(self._rows[id(team)]) if sorts else {}
        if sorts and outlook is not None:
            values[PLAYOFF_COLUMN] = _chance_value(outlook)
        return team_row(
            name,
            [text(cell) for cell in cells],
            groups,
            [
                f' data-sort="{values[column]}"' if column in values else ""
                for column in flat(groups)
            ],
            title=team.official_name,
        )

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
                f"<h2>{text(label)}</h2>",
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
        return text(", ".join(self._names.of(team) for team in teams))

    def _glossary(self, groups: Sequence[Sequence[str]]) -> list[str]:
        """The tab's columns, then the marks the bracket can give: a bye mark
        only with byes, the wild card marks only with wild cards."""
        items = [
            glossary_item(column, self._meanings[column]) for column in flat(groups)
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
        return glossary(items)


def _sort_values(row: Row) -> dict[str, str]:
    """What each sortable column of a team sorts by: its number; PCT the
    W-L-T % to six decimals, far past the three it shows; STRK the run's
    length, a losing run below zero and no run zero."""
    overall = row.overall
    games = overall.wins + overall.losses + overall.ties
    run = int(row.streak[1:]) if row.streak[:1] in ("W", "L") else 0
    return {
        "W": str(overall.wins),
        "L": str(overall.losses),
        "T": str(overall.ties),
        "PCT": f"{float(wlt_percentage(overall.wins, overall.ties, games)):.6f}",
        "PF": str(row.points_for),
        "PA": str(row.points_against),
        "DIFF": str(row.points_for - row.points_against),
        "STRK": str(-run if row.streak.startswith("L") else run),
    }


def _chance_value(outlook: TeamOutlook) -> str:
    """What PLAYOFF % sorts by: 1 for a team that is in and 0 for one that is
    out, as `100%` and `0%` say; else its chance, to six decimals."""
    if outlook.clinched_berth:
        return "1.000000"
    if outlook.eliminated:
        return "0.000000"
    return f"{float(outlook.chance):.6f}"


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
    lines = ['<div class="scenario">', f"<h4>{text(scenario.heading)}</h4>"]
    for condition in scenario.conditions:
        lines.append(f"<p>{text(condition.intro)}</p>")
        if condition.items:
            tag = "ol" if condition.numbered else "ul"
            lines.append(f"<{tag}>")
            lines += [f"<li>{text(item)}</li>" for item in condition.items]
            lines.append(f"</{tag}>")
    return [*lines, "</div>"]
