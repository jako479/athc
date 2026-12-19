"""Tests for athc.fpi.html: the Football Power Index page, on small leagues
built in code."""

from __future__ import annotations

import re
from dataclasses import replace
from fractions import Fraction

import pytest

from athc.fbpro98_lge import LgeFile, Team
from athc.fpi import PowerRow, Projection, Projections, page, power_rows, projections_of
from athc.standings.records import Split
from tests.unit.fbpro98_standings.leagues import (
    Pairing,
    Played,
    Scheduled,
    build_league,
    win,
)

# Conference 1: divisions A, B and C, D. Conference 2: E, F and G, H.
TWO = [[["A", "B"], ["C", "D"]], [["E", "F"], ["G", "H"]]]
# Two places a conference, no byes.
FOUR: list[list[Pairing]] = [[(None, None)] * 2, [(None, None)]]
PLAYED: list[Played] = [win("A", "B"), win("C", "D", by=20), win("E", "F", by=3)]
LEFT: list[list[Scheduled]] = [[("A", "E"), ("B", "F"), ("C", "G"), ("D", "H")]]
NOTE = (
    "FPI is each team's strength in points against an average team, from "
    "FiveThirtyEight's Elo ratings of the games played. Projections come from "
    "10,000 seasons played out with those ratings, the results so far and the "
    "games left."
)


@pytest.fixture(autouse=True)
def few_seasons(monkeypatch: pytest.MonkeyPatch) -> None:
    """200 seasons: no test here reads a drawn share."""
    monkeypatch.setattr("athc.fpi.projections.SIMULATIONS", 200)


def _league(unplayed: list[list[Pairing]] = FOUR) -> LgeFile:
    lge = build_league(TWO, PLAYED, unplayed=unplayed, left=LEFT)
    lge.base_year, lge.seasons_played = 1998, 51
    return lge


def _page(lge: LgeFile, league: str = "PNFL") -> str:
    return page(league, lge, power_rows(lge), projections_of(lge))


def _team(lge: LgeFile, name: str) -> Team:
    (team,) = (team for team in lge.teams if team.name == name)
    return team


def _between(html: str, start: str, end: str) -> str:
    begin = html.index(start)
    return html[begin : html.index(end, begin)]


def _section(html: str, tab: str) -> str:
    return _between(html, f'<section class="tab-{tab}">', "</section>")


def _columns(section: str) -> list[str]:
    """The header cells after the team's."""
    head = _between(section, '<tr class="head">', "</tr>")
    return re.findall(r"<th[^>]*>([^<]*)</th>", head)[1:]


def _teams(section: str) -> list[str]:
    return re.findall(
        r'<td class="team"(?: title="[^"]*")?><div class="cut">(.*?)</div></td>',
        section,
    )


def _row(section: str, name: str) -> str:
    """The row of the team named `name`, from its team cell."""
    cut = section.index(f'<div class="cut">{name}</div></td>')
    return section[section.rindex('<td class="team"', 0, cut) :].split("</tr>")[0]


def _cells(section: str, name: str) -> list[str]:
    """The cells after the team's, of the row of the team named `name`."""
    row = _row(section, name)
    return re.findall(r"<td[^>]*>(.*?)</td>", row)[1:]


def _glossary(section: str) -> list[str]:
    glossary = _between(section, '<div class="glossary">', "</div>")
    return re.findall(r"<li><b>(.*?):</b>", glossary)


def test_two_tabs_css_only():
    html = _page(_league())
    assert html.startswith("<!DOCTYPE html>\n")
    # One script, inline, closing the body: it sorts; the tabs need none.
    assert html.endswith("</script>\n</body>\n</html>\n")
    assert html.count("<script") == 1
    assert html.count("<script>") == 1
    assert " src=" not in html
    assert "<link" not in html
    assert "\r" not in html
    tabs = re.findall(r'<label for="tab-(\w+)"[^>]*>([^<]+)</label>', html)
    assert tabs == [("fpi", "FPI"), ("projections", "Projections")]
    assert re.search(r'id="tab-fpi"[^>]*checked>', html)
    assert not re.search(r'id="tab-projections"[^>]*checked>', html)
    assert html.index('<section class="tab-fpi">') < html.index(
        '<section class="tab-projections">'
    )
    assert html.count("<section") == 2
    for tab in ("fpi", "projections"):
        assert f".pick-{tab}:checked ~ .tab-{tab}" in html
        assert f".pick-{tab}:focus-visible ~ .tabs .for-{tab}" in html


def test_heading_and_title():
    html = _page(_league())
    assert "<title>PNFL Football Power Index 2049</title>" in html
    assert '<h1 class="for-fpi">PNFL Football Power Index 2049</h1>' in html
    assert '<h1 class="for-projections">PNFL Football Power Index 2049</h1>' in html


def test_fpi_columns_and_groups():
    fpi = _section(_page(_league()), "fpi")
    assert _columns(fpi) == [
        "W-L-T", "FPI", "RK", "TREND", "OFF", "DEF", "SOS", "REM SOS",
    ]  # fmt: skip
    # The headers' tooltips have a test of their own.
    fpi = re.sub(r' title="[^"]*"', "", fpi)
    assert (
        '<tr class="groups"><th class="team"></th><th class="sep" colspan="1"></th>'
        '<th class="sep" colspan="5">POWER INDEX</th>'
        '<th class="sep" colspan="2">RANKS</th></tr>\n'
        '<tr class="head"><th class="team" data-first="asc" tabindex="0">TEAM</th>'
        '<th class="sep" data-first="desc" tabindex="0">W-L-T</th>'
        '<th class="sep" data-first="desc" tabindex="0" aria-sort="descending">FPI</th>'
    ) in fpi
    assert (
        '<th class="sep" data-first="asc" tabindex="0">SOS</th>'
        '<th data-first="asc" tabindex="0">REM SOS</th>'
    ) in fpi
    assert fpi.count("<table>") == 1
    assert len(_teams(fpi)) == 8


def _with_rounds(found: Projections, names: tuple[str, ...]) -> Projections:
    rows = tuple(
        replace(row, rounds=(Fraction(1, 2),) * len(names)) for row in found.rows
    )
    return replace(found, rows=rows, round_names=names)


@pytest.mark.parametrize(
    ("names", "columns"),
    [
        ((), ["PLAYOFF%", "WIN DIV%", "WIN SB%"]),
        (("SB",), ["PLAYOFF%", "WIN DIV%", "MAKE SB%", "WIN SB%"]),
        (("CONF", "SB"), ["PLAYOFF%", "WIN DIV%", "MAKE CONF%", "MAKE SB%", "WIN SB%"]),
        (
            ("DIV", "CONF", "SB"),
            ["PLAYOFF%", "WIN DIV%", "MAKE DIV%", "MAKE CONF%", "MAKE SB%", "WIN SB%"],
        ),
        (("RD 2", "SB"), ["PLAYOFF%", "WIN DIV%", "MAKE RD 2%", "MAKE SB%", "WIN SB%"]),
    ],
)
def test_projection_columns_follow_the_rounds(
    names: tuple[str, ...], columns: list[str]
):
    lge = _league()
    found = _with_rounds(projections_of(lge), names)
    section = _section(page("PNFL", lge, power_rows(lge), found), "projections")
    assert _columns(section) == ["W-L-T", "PROJ W-L", *columns]
    assert _glossary(section) == ["W-L-T", "PROJ W-L", *columns]
    # A line before the records and before the chances.
    assert re.findall(r'<th class="sep"[^>]*>([^<]*)</th>', section) == [
        "W-L-T",
        "PLAYOFF%",
    ]
    assert 'class="groups"' not in section
    assert section.count("<table>") == 1


def test_pnfl_shape_columns():
    # Two places a conference and two rounds: the final alone has a column.
    projections = _section(_page(_league()), "projections")
    assert _columns(projections) == [
        "W-L-T", "PROJ W-L", "PLAYOFF%", "WIN DIV%", "MAKE SB%", "WIN SB%",
    ]  # fmt: skip
    assert len(_teams(projections)) == 8
    meaning = "Chance to make the Super Bowl, according to FPI."
    assert f"<li><b>MAKE SB%:</b> {meaning}</li>" in projections


def test_no_bracket_shows_the_reason():
    html = _page(_league(unplayed=[]))
    projections = _section(html, "projections")
    assert projections.startswith(
        '<section class="tab-projections">\n'
        "<p>The league file has no playoff games.</p>\n<table>"
    )
    assert _columns(projections) == ["W-L-T", "PROJ W-L"]
    assert _glossary(projections) == ["W-L-T", "PROJ W-L"]
    assert len(_teams(projections)) == 8
    assert "<p>The league file" not in _section(html, "fpi")
    with_bracket = _section(_page(_league()), "projections")
    assert with_bracket.startswith('<section class="tab-projections">\n<table>')


def _made_up(lge: LgeFile) -> tuple[list[PowerRow], Projections]:
    """Rows with values chosen to show every format."""
    a, b, c, d = lge.teams[:4]
    power = [
        PowerRow(a, Split(13, 1, 0), 8.7, 1, 2, -0.04, -0.5, 3, None),
        PowerRow(b, Split(9, 4, 1), 0.04, 2, -1, 0.05, 12.26, None, 11),
        PowerRow(c, Split(0, 0, 0), -0.049, 3, 0, 0.0, -10.96, 1, 2),
        PowerRow(d, Split(2, 12, 0), -12.0, 4, None, 1.0, -1.0, 2, 1),
    ]
    half = Fraction(1, 2)
    projections = Projections(
        rows=(
            Projection(
                a,
                12.6,
                4.4,
                Fraction(1),
                Fraction(37249, 100000),
                (Fraction(3725, 10000), Fraction(9999, 10000)),
                Fraction(0),
            ),
            Projection(b, 9.0, 5.0, half, half, (half, half), Fraction(1, 2000)),
            Projection(
                c,
                0.04,
                15.96,
                Fraction(9995, 10000),
                Fraction(4, 10000),
                (Fraction(5, 10000), Fraction(372, 1000)),
                Fraction(1),
            ),
            Projection(d, 9.0, 7.0, half, half, (half, half), half),
        ),
        round_names=("CONF", "SB"),
        no_bracket=None,
    )
    return power, projections


def test_cell_formats():
    lge = build_league([[["A", "B", "C", "D"]]])
    html = page("PNFL", lge, *_made_up(lge))
    fpi = _section(html, "fpi")
    assert _cells(fpi, "A") == [
        "13-1-0", "8.7", "1", '<span class="up">&uarr;2</span>', "0.0", "-0.5", "3", "--",
    ]  # fmt: skip
    assert _cells(fpi, "B") == [
        "9-4-1", "0.0", "2", '<span class="down">&darr;1</span>', "0.1", "12.3", "--", "11",
    ]  # fmt: skip
    assert _cells(fpi, "C") == [
        "0-0-0", "0.0", "3", '<span class="same">--</span>', "0.0", "-11.0", "1", "2",
    ]  # fmt: skip
    assert _cells(fpi, "D") == [
        "2-12-0", "-12.0", "4", '<span class="same">--</span>', "1.0", "-1.0", "2", "1",
    ]  # fmt: skip
    projections = _section(html, "projections")
    # A share rounds half up, exactly: 37.249 down, 37.25 up.
    assert _cells(projections, "A") == [
        "13-1-0", "12.6-4.4", "100.0", "37.2", "37.3", "100.0", "0.0",
    ]  # fmt: skip
    assert _cells(projections, "B") == [
        "9-4-1", "9.0-5.0", "50.0", "50.0", "50.0", "50.0", "0.1",
    ]  # fmt: skip
    assert _cells(projections, "C") == [
        "0-0-0", "0.0-16.0", "100.0", "0.0", "0.1", "37.2", "100.0",
    ]  # fmt: skip


def _sorts(section: str, name: str) -> list[str | None]:
    """Each cell's `data-sort` after the team's, None for a cell without
    one, of the row of the team named `name`."""
    row = _row(section, name)
    found: list[str | None] = []
    for attributes in re.findall(r"<td([^>]*)>", row)[1:]:
        value = re.search(r'data-sort="([^"]*)"', attributes)
        found.append(value.group(1) if value else None)
    return found


def test_cells_carry_their_sort_values():
    # The exact value, never the rounded text; a `--` cell has none, but a
    # TREND of no change has 0.
    lge = build_league([[["A", "B", "C", "D"]]])
    html = page("PNFL", lge, *_made_up(lge))
    fpi = _section(html, "fpi")
    assert _sorts(fpi, "A") == [
        "0.928571", "8.700000", "1", "2", "-0.040000", "-0.500000", "3", None,
    ]  # fmt: skip
    assert _sorts(fpi, "B") == [
        "0.660714", "0.040000", "2", "-1", "0.050000", "12.260000", None, "11",
    ]  # fmt: skip
    assert _sorts(fpi, "C") == [
        "0.000000", "-0.049000", "3", "0", "0.000000", "-10.960000", "1", "2",
    ]  # fmt: skip
    assert _sorts(fpi, "D")[3] is None
    projections = _section(html, "projections")
    assert _sorts(projections, "A") == [
        "0.928571", "12.600000", "1.000000", "0.372490", "0.372500", "0.999900",
        "0.000000",
    ]  # fmt: skip
    assert _sorts(projections, "C")[:2] == ["0.000000", "0.040000"]
    # The team sorts by its name: the cell carries no value.
    assert 'class="team" data-sort' not in html
    assert '<td class="team" title="A"><div class="cut">A</div></td>' in fpi


def test_cells_without_a_bracket_carry_their_sort_values():
    projections = _section(_page(_league(unplayed=[])), "projections")
    # C won its one game and is favored in the one left.
    values = _sorts(projections, "C")
    assert values[0] == "1.000000"
    assert values[1] is not None and 1.5 < float(values[1]) < 1.6
    assert len(values) == 2


FIRST = {
    "TEAM": "asc",
    "W-L-T": "desc",
    "FPI": "desc",
    "RK": "asc",
    "TREND": "desc",
    "OFF": "desc",
    "DEF": "desc",
    "SOS": "asc",
    "REM SOS": "asc",
    "PROJ W-L": "desc",
    "PLAYOFF%": "desc",
    "WIN DIV%": "desc",
    "MAKE RD 2%": "desc",
    "MAKE DIV%": "desc",
    "MAKE CONF%": "desc",
    "MAKE SB%": "desc",
    "WIN SB%": "desc",
}


def _headers(section: str) -> list[tuple[str, str]]:
    """Each header's attributes and name, the team's first."""
    head = _between(section, '<tr class="head">', "</tr>")
    return re.findall(r"<th([^>]*)>([^<]*)</th>", head)


@pytest.mark.parametrize("tab", ["fpi", "projections"])
def test_headers_say_which_end_comes_first(tab: str):
    lge = _league()
    found = _with_rounds(projections_of(lge), ("RD 2", "DIV", "CONF", "SB"))
    section = _section(page("PNFL", lge, power_rows(lge), found), tab)
    headers = _headers(section)
    assert len(headers) == (9 if tab == "fpi" else 10)
    for attributes, name in headers:
        assert f'data-first="{FIRST[name]}"' in attributes
        assert 'tabindex="0"' in attributes
    # The row naming the groups does not sort.
    groups = section.split('<tr class="head">')[0]
    assert "data-first" not in groups
    assert "tabindex" not in groups


def test_page_opens_sorted():
    html = _page(_league())
    for tab, column in (("fpi", "FPI"), ("projections", "PROJ W-L")):
        headers = _headers(_section(html, tab))
        assert [name for attributes, name in headers if "aria-sort" in attributes] == [
            column
        ]
        assert f'aria-sort="descending">{column}</th>' in _section(html, tab)


def test_sortable_headers_look_it():
    html = _page(_league())
    # Only once the script has run, which marks each table it sorts: without
    # script the headers do nothing, and do not look as if they did.
    assert (
        "table.sorts tr.head th[data-first] { cursor: pointer; "
        "text-decoration: underline; user-select: none; }" in html
    )
    assert 'classList.add("sorts")' in _between(html, "<script>", "</script>")
    assert '<table class="sorts"' not in html
    assert 'tr.head th[aria-sort="ascending"]::after' in html
    assert 'tr.head th[aria-sort="descending"]::after' in html


def test_the_script_sorts_by_the_cells_values():
    html = _page(_league())
    script = _between(html, "<script>", "</script>")
    # It reads the values the cells carry, never their text, but the team's.
    for word in ("dataset.sort", "dataset.first", "aria-sort", "textContent"):
        assert word in script
    assert "Enter" in script
    assert "alt" in script
    # No library and no outside request.
    for word in ("http", "import", "fetch", "require("):
        assert word not in script


def test_trend_colors():
    html = _page(_league())
    assert ".up { color: #094; }" in html
    assert ".down { color: #d00; }" in html
    assert ".same { color: #6c6d6f; }" in html


def test_orders():
    lge = build_league([[["A", "B", "C", "D"]]])
    power, projections = _made_up(lge)
    html = page("PNFL", lge, power[::-1], projections)
    # FPI in rank order, whatever order the rows come in.
    assert _teams(_section(html, "fpi")) == ["A", "B", "C", "D"]
    # Projections by wins, most first; B and D, level at 9.0, in rank order.
    assert _teams(_section(html, "projections")) == ["A", "B", "D", "C"]


def test_level_projected_wins_are_level_whatever_order_they_were_added_in():
    # 0.1 + 0.2 is not quite 0.3 as a float: the two teams are level all the
    # same, so the better rank comes first.
    lge = build_league([[["A", "B", "C", "D"]]])
    power, projections = _made_up(lge)
    a, b, c, d = projections.rows
    rows = (replace(a, wins=0.3), replace(b, wins=0.1 + 0.2), c, d)
    assert rows[1].wins > rows[0].wins
    html = page("PNFL", lge, power, replace(projections, rows=rows))
    assert _teams(_section(html, "projections"))[:2] == ["D", "A"]
    assert _teams(_section(html, "projections"))[2:] == ["B", "C"]


def test_real_rows_in_their_orders():
    lge = _league()
    html = _page(lge)
    power = power_rows(lge)
    assert _teams(_section(html, "fpi")) == [row.team.name for row in power]
    rank = {row.team.name: row.rank for row in power}
    found = {row.team.name: row for row in projections_of(lge).rows}
    order = sorted(found, key=lambda name: (-found[name].wins, rank[name]))
    assert _teams(_section(html, "projections")) == order
    # C won by the most and has a game left: the most projected wins.
    assert order[0] == "C"


def test_tables_as_wide_as_their_columns():
    # No width of their own: each table is its columns, the team column the
    # frame's 165 pixels.
    html = _page(_league())
    assert "max-width" not in html.split("body {")[1].split("}")[1]
    for tab in ("fpi", "projections"):
        assert f".tab-{tab} table" not in html
        assert '<td class="team" title="A"><div class="cut">A</div></td>' in (
            _section(html, tab)
        )
    assert "<colgroup>" not in html
    assert "<col " not in html


def test_number_columns_one_width():
    # Each as wide as the longest heading, REM SOS, needs with 9 pixels a
    # side, so no column stands apart.
    html = _page(_league())
    assert (
        ".tab-fpi tr.head th:not(.team), .tab-fpi td:not(.team) {\n"
        "  width: 46px; padding-left: 9px; padding-right: 9px;\n"
        "}\n" in html
    )
    # Projections' are one width too: what its longest heading, MAKE CONF%,
    # needs.
    assert ".tab-projections :is(tr.head th, td):not(.team) { width: 74px; }\n" in html


def test_w_l_t_one_width_on_both_tabs():
    # 81 pixels on both tabs: a record as wide as the widest the page shows
    # (36), with as much room before it as the FPI column leaves before its
    # numbers (36), and 9 pixels a side. Last, so it wins over each tab's rule.
    html = _page(_league())
    rule = (
        ".tab-fpi :is(tr.head th, td):nth-child(2),\n"
        ".tab-projections :is(tr.head th, td):nth-child(2) {\n"
        "  width: 63px; padding-left: 9px; padding-right: 9px;\n"
        "}\n"
    )
    assert rule in html
    assert html.index(rule) > html.index("{ width: 74px; }")
    # W-L-T is each row's second cell on both tabs.
    for tab in ("fpi", "projections"):
        assert _columns(_section(html, tab))[0] == "W-L-T"


def test_no_group_buttons_no_marks():
    html = _page(_league())
    assert 'class="buttons"' not in html
    assert ".buttons" not in html
    assert ".group-" not in html
    assert "<sup>" not in html
    assert '<span class="seed">' not in html
    assert '<tr class="gap">' not in html
    # Every second row shaded, as on the standings page.
    assert _section(html, "fpi").count('<tr class="alt">') == 4


def test_note_and_glossaries():
    html = _page(_league())
    for tab in ("fpi", "projections"):
        section = _section(html, tab)
        assert (
            f'</table>\n<p class="note">{NOTE}</p>\n<div class="glossary">' in section
        )
    fpi = _section(html, "fpi")
    assert _glossary(fpi) == [
        "W-L-T", "FPI", "RK", "TREND", "OFF", "DEF", "SOS", "REM SOS",
    ]  # fmt: skip
    for line in (
        "<li><b>W-L-T:</b> Wins, losses and ties.</li>",
        "<li><b>FPI:</b> Football Power Index that measures team's true strength "
        "on net points scale; expected point margin vs average opponent on neutral "
        "field.</li>",
        "<li><b>RK:</b> Football Power Index rank vs all PNFL teams.</li>",
        "<li><b>TREND:</b> FPI Rank change from previous week.</li>",
        "<li><b>OFF:</b> Offensive component of FPI. Offensive contribution to "
        "expected point margin vs average opponent on neutral field.</li>",
        "<li><b>DEF:</b> Defensive component of FPI. Defensive contribution to "
        "expected point margin vs average opponent on neutral field.</li>",
        "<li><b>SOS:</b> Rank among all PNFL teams of games already played schedule "
        "strength, from perspective of an average PNFL team. 1 is the hardest.</li>",
        "<li><b>REM SOS:</b> Rank among all PNFL teams of remaining schedule "
        "strength, from perspective of an average team. 1 is the hardest.</li>",
    ):
        assert line in fpi


def test_projection_meanings():
    lge = _league()
    found = _with_rounds(projections_of(lge), ("RD 2", "DIV", "CONF", "SB"))
    section = _section(page("PNFL", lge, power_rows(lge), found), "projections")
    for line in (
        "<li><b>W-L-T:</b> Wins, losses and ties.</li>",
        "<li><b>PROJ W-L:</b> Projected overall W-L, accounting for results to "
        "date and FPI-based projections for remaining scheduled games.</li>",
        "<li><b>PLAYOFF%:</b> Chance to make the PNFL playoffs, according to FPI.</li>",
        "<li><b>WIN DIV%:</b> Chance to win the division, according to FPI.</li>",
        "<li><b>MAKE RD 2%:</b> Chance to make round 2 of the playoffs, according "
        "to FPI.</li>",
        "<li><b>MAKE DIV%:</b> Chance to make the division playoffs, according to "
        "FPI.</li>",
        "<li><b>MAKE CONF%:</b> Chance to make the conference championship game, "
        "according to FPI.</li>",
        "<li><b>MAKE SB%:</b> Chance to make the Super Bowl, according to FPI.</li>",
        "<li><b>WIN SB%:</b> Chance to win the Super Bowl, according to FPI.</li>",
    ):
        assert line in section


def test_headers_carry_their_glossary_text():
    # ESPN's headers do: hovering one shows what its glossary line says.
    lge = _league()
    html = _page(lge, league="P&L")
    fpi = _between(_section(html, "fpi"), '<tr class="head">', "</tr>")
    assert ' title="FPI Rank change from previous week."' in fpi
    assert ' title="Football Power Index rank vs all P&amp;L teams."' in fpi
    assert fpi.count(" title=") == 8
    # The team's header has none, as on ESPN.
    assert "title=" not in fpi[: fpi.index("</th>")]
    projections = _between(_section(html, "projections"), '<tr class="head">', "</tr>")
    assert ' title="Chance to win the Super Bowl, according to FPI."' in projections
    assert projections.count(" title=") == 6
    # Every glossary line is some header's tooltip, word for word; in an
    # attribute the apostrophe is written as a character reference.
    for column, meaning in re.findall(r"<li><b>(.*?):</b> (.*?)</li>", html):
        assert f' title="{meaning.replace("'", "&#x27;")}"' in html, column


def test_names_are_escaped():
    lge = _league()
    _team(lge, "A").name = "A&M <B>"
    html = _page(lge, league="P&L")
    assert "A&M <B>" not in html
    for tab in ("fpi", "projections"):
        assert (
            '<td class="team" title="A&amp;M &lt;B&gt;">'
            '<div class="cut">A&amp;M &lt;B&gt;</div></td>'
        ) in _section(html, tab)
    assert "<title>P&amp;L Football Power Index 2049</title>" in html
    assert '<h1 class="for-fpi">P&amp;L Football Power Index 2049</h1>' in html
