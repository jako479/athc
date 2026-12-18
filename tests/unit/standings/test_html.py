"""Tests for athc.standings.html: the ESPN-style standings page, on small
leagues built in code."""

from __future__ import annotations

import re
from dataclasses import replace

import pytest

from athc.fbpro98_lge import LgeFile, Team
from athc.fbpro98_standings import NoBracket, Standings
from athc.standings import page
from athc.standings.race import picture_of
from athc.standings.scenarios import Scenario, scenarios_of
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
# Four places a conference: two wild cards.
EIGHT: list[list[Pairing]] = [[(None, None)] * 4, [(None, None)] * 2, [(None, None)]]
# Six places a conference, the first two with a bye: rounds of 4, 4, 2, 1.
BYES: list[list[Pairing]] = [
    [(None, None)] * 4,
    [(None, None)] * 4,
    [(None, None)] * 2,
    [(None, None)],
]
# A won its division; B lost both.
PLAYED: list[Played] = [win("A", "B"), win("A", "B")]
WEEK: list[Scheduled] = [("A", "E"), ("B", "F"), ("C", "G"), ("D", "H")]
LEFT: list[list[Scheduled]] = [WEEK]


def _league(
    games: list[Played] = PLAYED,
    left: list[list[Scheduled]] = LEFT,
    unplayed: list[list[Pairing]] = FOUR,
    shape: list[list[list[str]]] = TWO,
) -> LgeFile:
    lge = build_league(shape, games, unplayed=unplayed, left=left)
    lge.base_year, lge.seasons_played = 1998, 51
    return lge


def _page(lge: LgeFile, league: str = "PNFL") -> str:
    standings = Standings(lge, seed=0)
    picture = picture_of(lge, seed=0)
    scenarios: tuple[tuple[Scenario, ...], ...] = (
        () if isinstance(picture, NoBracket) else scenarios_of(picture, lge, standings)
    )
    return page(league, lge, standings, picture, scenarios)


def _team(lge: LgeFile, name: str) -> Team:
    (team,) = (team for team in lge.teams if team.name == name)
    return team


def _between(html: str, start: str, end: str) -> str:
    begin = html.index(start)
    return html[begin : html.index(end, begin)]


def _section(html: str, tab: str) -> str:
    return _between(html, f'<section class="tab-{tab}">', "</section>")


def _group(section: str, group: str) -> str:
    return _between(section, f'<div class="group-{group}">', "</div>")


def _heads(html: str) -> list[str]:
    """Each section's first header cell."""
    return re.findall(r'<tr class="head"><th class="team">([^<]*)</th>', html)


def _columns(table_html: str) -> list[str]:
    """The header cells after the first, of the first section."""
    head = _between(table_html, '<tr class="head">', "</tr>")
    return re.findall(r"<th[^>]*>([^<]*)</th>", head)[1:]


def _teams(html: str) -> list[str]:
    """Each team cell's name, marks and seeds left out."""
    cells = re.findall(r'<td class="team">(.*?)</td>', html)
    return [re.sub(r"<span[^>]*>.*?</span>|<sup>.*?</sup>", "", cell) for cell in cells]


def _tabs(html: str) -> list[tuple[str, str]]:
    return re.findall(r'<label for="tab-(\w+)"[^>]*>([^<]+)</label>', html)


ESPN_TABS = [
    ("standings", "Standings"),
    ("playoff", "Playoff"),
    ("expanded", "Expanded"),
    ("vs", "Vs. Division"),
]


def test_tabs_css_only():
    # One week left: ESPN's four tabs, then Playoff Picture.
    html = _page(_league())
    assert html.startswith("<!DOCTYPE html>\n")
    assert html.endswith("</html>\n")
    assert "<script" not in html
    assert "<link" not in html
    assert "\r" not in html
    assert _tabs(html) == [*ESPN_TABS, ("picture", "Playoff Picture")]
    assert '<input type="radio" name="tab" id="tab-standings" class="pick ' in html
    assert re.search(r'id="tab-standings"[^>]*checked>', html)
    assert not re.search(r'id="tab-(playoff|expanded|vs|picture)"[^>]*checked>', html)
    for tab in ("standings", "playoff", "expanded", "vs", "picture"):
        assert f'<section class="tab-{tab}">' in html
        assert f".pick-{tab}:checked ~ .tab-{tab}" in html


def test_playoff_picture_tab_only_with_two_weeks_left():
    # Three weeks left (week 1 has a game left), or no bracket: ESPN's four.
    three = _league([win("A", "B")], left=[[("C", "D")], [("A", "E")], [("C", "G")]])
    for html in (_page(three), _page(_league(unplayed=[]))):
        assert _tabs(html) == ESPN_TABS
        assert '<section class="tab-picture">' not in html
        assert '<h1 class="for-picture">' not in html
        assert '<div class="picture">' not in html


@pytest.mark.parametrize(
    ("tab", "heading"),
    [
        ("standings", "PNFL Standings 2049"),
        ("playoff", "PNFL Playoff Standings 2049"),
        ("expanded", "PNFL Expanded Standings 2049"),
        ("vs", "PNFL Vs. Division Standings 2049"),
        ("picture", "PNFL Playoff Picture 2049"),
    ],
)
def test_headings_with_season(tab: str, heading: str):
    html = _page(_league())
    assert f'<h1 class="for-{tab}">{heading}</h1>' in html
    assert "<title>PNFL Standings 2049</title>" in html


def test_group_buttons_on_every_tab_but_playoff():
    html = _page(_league())
    for tab in ("standings", "expanded", "vs"):
        section = _section(html, tab)
        buttons = re.findall(
            r'<label for="[\w-]+" class="for-(\w+)">(\w+)</label>', section
        )
        assert buttons == [
            ("league", "League"),
            ("conference", "Conference"),
            ("division", "Division"),
        ]
        assert re.search(rf'id="{tab}-division"[^>]*checked>', section)
        assert not re.search(rf'id="{tab}-(league|conference)"[^>]*checked>', section)
    assert 'class="buttons"' not in _section(html, "playoff")


def test_division_conference_league_tables():
    # C1: A 2-0 and C 1-0 win their divisions; D 0-1, B 0-2. By record: A,
    # C, then D above B.
    lge = _league([win("A", "B"), win("A", "B"), win("C", "D")])
    standings = _section(_page(lge), "standings")
    assert _heads(_group(standings, "division")) == [
        "C1 D1",
        "C1 D2",
        "C2 D3",
        "C2 D4",
    ]
    division = _group(standings, "division")
    assert _teams(division)[:4] == ["A", "B", "C", "D"]
    conference = _group(standings, "conference")
    assert _heads(conference) == ["C1", "C2"]
    assert _teams(conference)[:4] == ["A", "C", "D", "B"]
    # Every team: A over C, then the 0-0 teams of C2 (level, by the coin),
    # then D (division net points -10) over B (-20).
    league = _group(standings, "league")
    assert _heads(league) == ["PNFL"]
    teams = _teams(league)
    assert teams[:2] == ["A", "C"]
    assert sorted(teams[2:6]) == ["E", "F", "G", "H"]
    assert teams[6:] == ["D", "B"]


def test_one_table_per_group():
    # One table per group, so every section's columns line up, in a frame
    # as wide as ESPN's.
    html = _page(_league())
    standings = _section(html, "standings")
    for group in ("league", "conference", "division"):
        assert _group(standings, group).count("<table>") == 1
    assert _section(html, "playoff").count("<table>") == 1
    assert "table-layout" not in html
    assert "max-width: 880px;" in html
    division = _group(standings, "division")
    assert division.count('<tr class="gap"><td colspan="14"></td></tr>') == 3
    assert division.count('<tr class="alt">') == 4


def test_each_tab_one_table_width_columns_left_to_the_browser():
    html = _page(_league())
    assert ".tab-standings table { width: 826px; }" in html
    assert ".tab-playoff table { width: 880px; }" in html
    assert ".tab-expanded table { width: 745px; }" in html
    assert ".tab-vs table { width: 548px; }" in html
    assert ".tab-rankings table { width: 300px; }" in html
    assert "<colgroup>" not in html
    assert "<col " not in html


def test_marks_do_not_stretch_rows():
    # A superscript's own line height would make a marked row 4 pixels
    # taller than the rest; zero keeps every row ESPN's 30 pixels.
    html = _page(_league())
    assert re.search(r"\nsup \{[^}]*line-height: 0;", html)


def test_one_conference_one_table():
    shape = [[["A", "B"], ["C", "D"]]]
    lge = _league(left=[[("A", "C"), ("B", "D")]], unplayed=FOUR[1:], shape=shape)
    html = _page(lge)
    standings = _section(html, "standings")
    assert _heads(_group(standings, "conference")) == ["C1"]
    assert _heads(_section(html, "playoff")) == ["C1"]


def test_standings_columns():
    standings = _section(_page(_league()), "standings")
    assert _columns(standings) == [
        "W", "L", "T", "PCT", "HOME", "AWAY", "DIV", "CONF",
        "PF", "PA", "DIFF", "STRK", "PLAYOFF %",
    ]  # fmt: skip
    assert _row(standings, "A").endswith('<td>W2</td><td class="sep">100%</td>')


def test_standings_columns_without_a_bracket():
    standings = _section(_page(_league(unplayed=[])), "standings")
    assert "PLAYOFF %" not in standings
    assert "<sup>" not in standings


def test_playoff_columns_and_seed_numbers():
    html = _page(_league())
    playoff = _section(html, "playoff")
    assert _columns(playoff) == [
        "W", "L", "T", "PCT", "DIV", "CONF", "SOS", "SOV", "REASON",
    ]  # fmt: skip
    seeds = re.findall(r'<span class="seed">(\d+)</span>', playoff)
    assert seeds == ["1", "2", "3", "4"] * 2
    # C1: A, its division's winner (C or D, 0-0, by the coin), the other,
    # then B: the conference standings.
    lge = _league()
    order = Standings(lge, seed=0).conference(lge.conferences[0])
    assert _teams(playoff)[:4] == [team.name for team in order]
    assert _teams(playoff)[0] == "A"
    assert _teams(playoff)[3] == "B"


def _row(html: str, name: str) -> str:
    """The cells of the first row whose team cell ends with `name`."""
    return html[html.index(f"{name}</td>") :].split("</tr>")[0]


def test_playoff_sos_and_sov():
    # A beat B twice: A's opponents are 0-2 (SOS .000), so are its victims.
    # B's are 2-0: SOS 1.000, no win.
    playoff = _section(_page(_league()), "playoff")
    # No line between CONF and SOS.
    assert '<td>.000</td><td>.000</td><td class="sep reason">' in _row(playoff, "A")
    assert '<td>1.000</td><td>.000</td><td class="sep reason">' in _row(playoff, "B")


def _reason(html: str, name: str) -> str:
    row = _row(_section(html, "playoff"), name)
    return re.findall(r'<td class="sep reason">(.*?)</td>', row)[0]


@pytest.mark.parametrize(
    ("games", "team", "text"),
    [
        (
            # A 2-0 is alone at the top of its division and of the winners.
            PLAYED,
            "A",
            "--",
        ),
        (
            # A and C are 1-1 winners; A beat C head-to-head.
            [win("A", "C"), win("C", "D"), win("E", "A")],
            "A",
            "Wins tie break over C based on head-to-head win percentage.",
        ),
    ],
    ids=["no tie", "one team"],
)
def test_reason_text(games: list[Played], team: str, text: str):
    assert _reason(_page(_league(games, unplayed=EIGHT)), team) == text


def test_reason_over_two_and_three_teams():
    # W 3-0 wins the division; A 3-3, B, C and D 2-2 are level at .500. A beat
    # B, C and D (head-to-head); then B beat C and D; C's 20-point win puts
    # it over D on net points.
    shape = [[["W", "A", "B", "C", "D"]], [["X"]]]
    games = [
        win("W", "X"),
        win("W", "X"),
        win("W", "X"),
        win("A", "B"),
        win("A", "C"),
        win("A", "D"),
        win("X", "A"),
        win("X", "A"),
        win("X", "A"),
        win("B", "C"),
        win("B", "D"),
        win("X", "B"),
        win("C", "X", by=20),
        win("C", "X"),
        win("D", "X"),
        win("D", "X"),
    ]
    lge = _league(games, left=[], unplayed=FOUR[1:], shape=shape)
    html = _page(lge)
    assert _reason(html, "A") == (
        "Wins tie break over B, C and D based on head-to-head win percentage."
    )
    assert _reason(html, "B") == (
        "Wins tie break over C and D based on head-to-head win percentage."
    )


def test_coin_toss_reason():
    # A and B each beat C and D by the same score: level through every step.
    lge = _league([win("A", "C"), win("B", "D"), win("A", "D"), win("B", "C")])
    html = _page(lge)
    standings = Standings(lge, seed=0)
    first, second = standings.division(lge.conferences[0].divisions[0])[:2]
    assert _reason(html, first.name) == (
        f"Wins tie break over {second.name} based on a coin toss."
    )


def test_no_reason_before_week_one():
    html = _page(_league([], left=[WEEK] * 3))
    playoff = _section(html, "playoff")
    reasons = re.findall(r'<td class="sep reason">(.*?)</td>', playoff)
    assert reasons == ["--"] * 8


def test_reason_names_two_teams_sharing_a_name():
    lge = _league([win("A", "C"), win("C", "D"), win("E", "A")], unplayed=EIGHT)
    for name, nickname in (("A", "Aces"), ("C", "Cats")):
        team = _team(lge, name)
        team.name, team.nickname = "Same", nickname
    html = _page(lge)
    playoff = _section(html, "playoff")
    assert (
        "Wins tie break over Same Cats based on head-to-head win percentage." in playoff
    )


def test_expanded_columns():
    lge = _league([win("A", "B"), ("A", 7, "B", 7)])
    _team(lge, "A").stadium_type = 2
    lge.weeks[0][0].overtime = True
    expanded = _section(_page(lge), "expanded")
    assert _columns(expanded) == [
        "W", "L", "T", "PCT", "GRASS", "TURF", "INDOORS", "OUTDOORS", "OVERTIME",
    ]  # fmt: skip
    assert _row(expanded, "A").endswith(
        '<td class="sep">1</td><td>0</td><td>1</td><td>.625</td>'
        '<td class="sep">0-0</td><td>1-0-1</td><td>1-0-1</td><td>0-0</td>'
        '<td class="sep">1-0</td>'
    )
    # No overtime game: `--`, as ESPN shows it.
    assert _row(expanded, "C").endswith('<td class="sep">--</td>')


def test_vs_division_columns():
    # AFC East (A, B), AFC West (C, D), NFC East (E, F), NFC West (G, H):
    # W-L-T-PCT, then the AFC's divisions, then the NFC's, a line before
    # each conference. A beat B twice and tied F: 2-0 against its own
    # division, 0-0-1 against NFC East, `--` against the rest.
    lge = _league([win("A", "B"), win("A", "B"), ("A", 7, "F", 7)])
    for conference, name in zip(lge.conferences, ("AFC", "NFC"), strict=True):
        conference.name = name
        for division, side in zip(conference.divisions, ("East", "West"), strict=True):
            division.name = side
    vs = _section(_page(lge), "vs")
    assert _columns(vs) == ["W", "L", "T", "PCT", "AFC E", "AFC W", "NFC E", "NFC W"]
    assert '<th class="sep">AFC E</th>' in vs
    assert '<th class="sep">NFC E</th>' in vs
    assert _row(vs, "A").endswith(
        '<td class="sep">2-0</td><td>--</td><td class="sep">0-0-1</td><td>--</td>'
    )
    assert "<li><b>AFC E:</b> Record vs AFC East</li>" in vs


def test_vs_division_shared_initials_use_the_whole_name():
    # The built league's divisions are D1 to D4: two of a conference share
    # the initial D, so each column names its whole division.
    vs = _section(_page(_league()), "vs")
    assert _columns(vs)[4:] == ["C1 D1", "C1 D2", "C2 D3", "C2 D4"]


def test_marks_before_names_on_every_tab():
    html = _page(_league())
    for tab in ("standings", "playoff", "expanded", "vs"):
        section = _section(html, tab)
        assert "<sup>z</sup>A</td>" in section
        assert "<sup>e</sup>B</td>" in section


@pytest.mark.parametrize("mark", ["*", "z", "y", "x", "e"])
def test_every_mark_before_the_name_on_every_tab(mark: str):
    # Each mark the race can give, put on A: a superscript before its name.
    lge = _league()
    standings = Standings(lge, seed=0)
    picture = picture_of(lge, seed=0)
    assert not isinstance(picture, NoBracket)
    races = tuple(
        replace(
            race,
            outlooks=tuple(
                replace(outlook, mark=mark) if outlook.team.name == "A" else outlook
                for outlook in race.outlooks
            ),
        )
        for race in picture.conferences
    )
    html = page("PNFL", lge, standings, replace(picture, conferences=races), ())
    for tab in ("standings", "playoff", "expanded", "vs"):
        assert f"<sup>{mark}</sup>A</td>" in _section(html, tab)


def test_glossary_per_tab():
    html = _page(_league())

    def items(tab: str) -> list[str]:
        glossary = _between(_section(html, tab), '<div class="glossary">', "</div>")
        return re.findall(r"<li><b>(.*?):</b>", glossary)

    marks = ["<sup>z</sup>", "<sup>e</sup>"]
    assert items("standings") == [
        "W", "L", "T", "PCT", "HOME", "AWAY", "DIV", "CONF",
        "PF", "PA", "DIFF", "STRK", "PLAYOFF %", *marks,
    ]  # fmt: skip
    assert items("playoff") == [
        "W", "L", "T", "PCT", "DIV", "CONF", "SOS", "SOV", "REASON", *marks,
    ]  # fmt: skip
    assert items("expanded") == [
        "W", "L", "T", "PCT", "GRASS", "TURF", "INDOORS", "OUTDOORS", "OVERTIME",
        *marks,
    ]  # fmt: skip


def test_reason_glossed_as_any_tie_break():
    # A division winner's REASON can be a division tie-break.
    playoff = _section(_page(_league()), "playoff")
    assert "<li><b>REASON:</b> Tie Break Used</li>" in playoff


def test_keyboard_focus_shows_on_tabs_and_buttons():
    html = _page(_league())
    for pick, where in (
        ("standings", "tabs"),
        ("playoff", "tabs"),
        ("expanded", "tabs"),
        ("rankings", "tabs"),
        ("league", "buttons"),
        ("conference", "buttons"),
        ("division", "buttons"),
    ):
        assert f".pick-{pick}:focus-visible ~ .{where} .for-{pick}" in html


def test_glossary_marks_the_bracket_can_give():
    def marks(html: str) -> list[str]:
        glossary = _between(
            _section(html, "standings"), '<div class="glossary">', "</div>"
        )
        return re.findall(r"<li><b><sup>(.)</sup>:</b>", glossary)

    assert marks(_page(_league())) == ["z", "e"]
    assert marks(_page(_league(unplayed=EIGHT))) == ["z", "y", "x", "e"]
    shape = [[["A", "B"], ["C", "D"], ["I", "J"]], [["E", "F"], ["G", "H"], ["K", "L"]]]
    assert marks(_page(_league(unplayed=BYES, shape=shape))) == [
        "*",
        "z",
        "y",
        "x",
        "e",
    ]
    assert marks(_page(_league(unplayed=[]))) == []


def test_playoff_picture_tab_with_two_weeks_left():
    # Two weeks left: weeks 1 and 2 played, A v E and C v G to go. The
    # picture is on its own tab, with no glossary; the Playoff tab's
    # glossary follows its table.
    two = _page(
        _league([win("A", "B"), win("C", "D")], left=[[("A", "E")], [("C", "G")]])
    )
    picture = _section(two, "picture")
    assert picture.startswith('<section class="tab-picture">\n<div class="picture">\n')
    assert "<h2>C1</h2>\n<p><b>Clinched:</b> " in picture
    assert "<p><b>Eliminated:</b> " in picture
    assert picture.index("<b>Eliminated:</b>") < picture.index("<h3>Scenarios</h3>")
    assert '<div class="glossary">' not in picture
    playoff = _section(two, "playoff")
    assert '<div class="picture">' not in playoff
    assert '</table>\n<div class="glossary">' in playoff


def test_picture_after_the_regular_season():
    picture = _section(_page(_league(left=[])), "picture")
    # One line each, the teams in conference order, commas between: D (0-0)
    # ranks above B (0-2).
    assert "<p><b>Clinched:</b> A, C</p>" in picture
    assert "<p><b>Eliminated:</b> D, B</p>" in picture
    assert "<h3>Scenarios</h3>" not in picture


def test_nothing_clinched_yet():
    picture = _section(_page(_league([], left=[WEEK, WEEK])), "picture")
    assert "<p><b>Clinched:</b> None yet.</p>" in picture
    assert "<p><b>Eliminated:</b> None yet.</p>" in picture


def test_no_bracket_shows_the_reason():
    playoff = _section(_page(_league(unplayed=[])), "playoff")
    assert "<p>The league file has no playoff games.</p>" in playoff
    assert '<div class="picture">' not in playoff
    assert _heads(playoff) == ["C1", "C2"]


# A 3-0, C 2-1; E, F, G and H 1-1; B and D 0-2, and they play each other
# last.
B_V_D_LAST: list[Played] = [
    win("A", "B"),
    win("A", "D"),
    win("A", "C"),
    win("C", "B"),
    win("E", "D"),
    win("F", "E"),
    win("G", "F"),
    win("H", "G"),
    win("C", "H"),
]


# FOUR with round 1 named: A and C, E and H, the teams the picture has in.
NAMED: list[list[Pairing]] = [[("A", "C"), ("E", "H")], [(None, None)]]


def _rankings(html: str) -> list[tuple[str, str]]:
    """Each Rankings row's number and team; the team empty while open."""
    return re.findall(
        r'<td class="team"><span class="seed">(\d+)</span>([^<]*)</td>',
        _section(html, "rankings"),
    )


def test_rankings_tab_last_once_the_regular_season_is_over():
    # Round 1 named: the four teams out of the playoffs have places 5 to 8;
    # the playoff teams' places stay open.
    html = _page(_league(left=[], unplayed=NAMED))
    assert _tabs(html) == [
        *ESPN_TABS,
        ("picture", "Playoff Picture"),
        ("rankings", "Rankings"),
    ]
    assert '<h1 class="for-rankings">PNFL Rankings 2049</h1>' in html
    assert not re.search(r'id="tab-rankings"[^>]*checked>', html)
    places = _rankings(html)
    assert [number for number, _ in places] == [str(n) for n in range(1, 9)]
    assert [team for _, team in places[:4]] == ["", "", "", ""]
    assert sorted(team for _, team in places[4:]) == ["B", "D", "F", "G"]


def test_rankings_tab_layout():
    # One table under the league's name, every second row shaded; no
    # glossary and no group buttons.
    html = _page(_league(left=[], unplayed=NAMED))
    rankings = _section(html, "rankings")
    assert rankings.count("<table>") == 1
    assert _heads(rankings) == ["PNFL"]
    assert rankings.count('<tr class="alt">') == 4
    assert '<div class="glossary">' not in rankings
    assert '<div class="buttons">' not in rankings
    assert ".pick-rankings:checked ~ .tab-rankings" in html
    assert ".pick-rankings:checked ~ .tabs .for-rankings" in html


def test_no_rankings_tab_while_a_regular_season_game_is_left():
    # B v D, the last game, is left; no playoff games, so no Playoff Picture.
    html = _page(_league(B_V_D_LAST, left=[[("B", "D")]], unplayed=[]))
    assert _tabs(html) == ESPN_TABS
    assert '<section class="tab-rankings">' not in html
    assert '<h1 class="for-rankings">' not in html


def test_rankings_tab_before_any_place_is_decided():
    # The regular season over, but round 1 names nobody yet: every place
    # open, its number only.
    html = _page(_league(left=[]))
    assert ("rankings", "Rankings") in _tabs(html)
    assert _rankings(html) == [(str(number), "") for number in range(1, 9)]


def test_rankings_tab_without_playoffs_every_place_decided():
    # B beat D: D is last, B 7th. No playoff games, so no Playoff Picture
    # tab, and with nobody in the playoffs every place is decided.
    html = _page(_league([*B_V_D_LAST, win("B", "D")], left=[], unplayed=[]))
    assert _tabs(html) == [*ESPN_TABS, ("rankings", "Rankings")]
    places = _rankings(html)
    assert places[:2] == [("1", "A"), ("2", "C")]
    assert places[-2:] == [("7", "B"), ("8", "D")]
    assert all(team for _, team in places)


def test_rankings_names_escaped():
    lge = _league(left=[], unplayed=NAMED)
    _team(lge, "B").name = "A&B <C>"
    rankings = _section(_page(lge, league="P&L"), "rankings")
    assert '<th class="team">P&amp;L</th>' in rankings
    assert "</span>A&amp;B &lt;C&gt;</td>" in rankings


def test_names_escaped():
    lge = _league()
    team = _team(lge, "A")
    team.name = "A&B <C>"
    html = _page(lge, league="P&L")
    assert "A&amp;B &lt;C&gt;" in html
    assert "A&B <C>" not in html
    assert "<title>P&amp;L Standings 2049</title>" in html
