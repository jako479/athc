"""Tests for athc.standings.frame: the style rules, tabs, table and glossary
the standings and power index pages share."""

from __future__ import annotations

from athc.standings.frame import (
    SORT_RULES,
    SORT_SCRIPT,
    document,
    glossary,
    glossary_item,
    sort_attributes,
    style,
    tab_bar,
    table,
    team_row,
)

TABS = [("a", 300), ("b", None)]
GROUPS = (("W",), ("X", "Y"))


def test_style_names_each_tab():
    css = style(TABS, groups=False)
    assert css.startswith("<style>\n")
    assert css.endswith("\n</style>")
    for key in ("a", "b"):
        assert f".pick-{key}:checked ~ .for-{key}" in css
        assert f".pick-{key}:checked ~ .tab-{key}" in css
        assert f".pick-{key}:checked ~ .tabs .for-{key}" in css
        assert f".pick-{key}:focus-visible ~ .tabs .for-{key}" in css
    assert ".tab-a table { width: 100%; max-width: 300px; }" in css
    assert ".tab-b table" not in css


def test_style_without_groups_has_no_button_rules():
    plain = style(TABS, groups=False)
    assert "section { display: none; }" in plain
    for rule in (".buttons", ".group-", ".pick-league", ".pick-division"):
        assert rule not in plain
    grouped = style(TABS, groups=True)
    assert (
        "section, .group-league, .group-conference, .group-division "
        "{ display: none; }" in grouped
    )
    assert ".pick-division:checked ~ .group-division { display: block; }" in grouped
    assert ".buttons label {" in grouped
    assert ".pick-division:focus-visible ~ .buttons .for-division" in grouped


def test_extra_rules_come_before_the_glossary():
    css = style(TABS, groups=False, extra=[".mine { color: red; }", ".too { top: 0; }"])
    assert ".seed {" in css
    seed = css.index(".seed {")
    assert seed < css.index(".mine { color: red; }\n.too { top: 0; }\n.glossary {")
    assert ".mine" not in style(TABS, groups=False)


def test_table_rules_come_right_after_the_widths():
    css = style(TABS, groups=False, table_rules=[".tab-a .team { border-right: 0; }"])
    assert (
        ".tab-a table { width: 100%; max-width: 300px; }\n.tab-a .team { border-right: 0; }\nth {"
        in css
    )
    assert ".tab-a .team" not in style(TABS, groups=False)


def test_table_group_names_row():
    sections = [("Head", ["<td>row</td>"])]
    named = table(sections, GROUPS, ["ONE", ""])
    row = (
        '<tr class="groups"><th class="team"></th>'
        '<th class="sep" colspan="1">ONE</th><th class="sep" colspan="2"></th></tr>'
    )
    assert named.count(row) == 1
    assert named.index(row) + 1 == named.index(
        '<tr class="head"><th class="team">Head</th>'
        '<th class="sep">W</th><th class="sep">X</th><th>Y</th></tr>'
    )
    plain = table(sections, GROUPS)
    assert not any('class="groups"' in line for line in plain)
    assert [line for line in named if line != row] == plain


def test_table_group_names_row_heads_every_section():
    sections = [("One", ["<td>1</td>"]), ("Two", ["<td>2</td>"])]
    named = table(sections, GROUPS, ["A&B", "C"])
    rows = [line for line in named if line.startswith('<tr class="groups">')]
    assert len(rows) == 2
    assert '<th class="sep" colspan="1">A&amp;B</th>' in rows[0]


def test_table_header_attributes():
    sections = [("Head", ["<td>row</td>"])]
    lines = table(sections, GROUPS, attributes={"Head": ' data-x="1"', "X": " hidden"})
    assert (
        '<tr class="head"><th class="team" data-x="1">Head</th>'
        '<th class="sep">W</th><th class="sep" hidden>X</th><th>Y</th></tr>'
    ) in lines
    assert table(sections, GROUPS, attributes={}) == table(sections, GROUPS)


def test_team_row_cell_attributes():
    cells = ["1", "2", "3"]
    assert team_row(
        "Name", cells, GROUPS, [' data-x="1"', "", " hidden"], title="Name"
    ) == (
        '<td class="team" title="Name"><div class="cut">Name</div></td>'
        '<td class="sep" data-x="1">1</td><td class="sep">2</td><td hidden>3</td>'
    )
    assert team_row("Name", cells, GROUPS, ["", "", ""], title="Name") == team_row(
        "Name", cells, GROUPS, title="Name"
    )


def test_tab_bar_first_tab_on():
    bar = tab_bar(
        [("a", "One"), ("b", "Two")], {"a": "Heading <A>", "b": "Heading B"}, "a"
    )
    assert bar == [
        '<input type="radio" name="tab" id="tab-a" class="pick pick-a" checked>',
        '<input type="radio" name="tab" id="tab-b" class="pick pick-b">',
        '<h1 class="for-a">Heading &lt;A&gt;</h1>',
        '<h1 class="for-b">Heading B</h1>',
        '<nav class="tabs">',
        '<label for="tab-a" class="for-a">One</label>',
        '<label for="tab-b" class="for-b">Two</label>',
        "</nav>",
    ]


def test_team_row_cuts_a_long_name_and_shows_it_whole_on_hover():
    # The name sits in a box of one width that ends a name too long for it
    # in an ellipsis; the cell shows the whole name on hover, escaped.
    assert team_row("<sup>z</sup>A&amp;M", ["1"], (("W",),), title='A&M "B"') == (
        '<td class="team" title="A&amp;M &quot;B&quot;">'
        '<div class="cut"><sup>z</sup>A&amp;M</div></td><td class="sep">1</td>'
    )
    css = style([("a", None)], groups=False)
    assert ".cut { width: 147px; overflow: hidden; text-overflow: ellipsis; }" in css


def test_team_row_is_the_team_cell_then_each_columns():
    assert team_row("<b>1</b>Name", ["1", "<i>2</i>", "3"], GROUPS, title="Name") == (
        '<td class="team" title="Name"><div class="cut"><b>1</b>Name</div></td>'
        '<td class="sep">1</td><td class="sep"><i>2</i></td><td>3</td>'
    )


def test_table_titles_give_headers_tooltips():
    sections = [("Head", ["<td>row</td>"])]
    titled = "\n".join(
        table(sections, GROUPS, titles={"W": 'Wins & "more"', "Y": "Why"})
    )
    assert '<th class="sep" title="Wins &amp; &quot;more&quot;">W</th>' in titled
    assert '<th class="sep">X</th><th title="Why">Y</th>' in titled
    # The team's header has none, and no header has one without `titles`.
    assert '<th class="team">Head</th>' in titled
    assert "title=" not in "\n".join(table(sections, GROUPS))


def test_sort_attributes_say_which_end_comes_first():
    found = sort_attributes(["A", "B", "C"], lowest_first=["B"], opened="C")
    assert found == {
        "A": ' data-first="desc" tabindex="0"',
        "B": ' data-first="asc" tabindex="0"',
        "C": ' data-first="desc" tabindex="0" aria-sort="descending"',
    }
    assert sort_attributes(["A"]) == {"A": ' data-first="desc" tabindex="0"'}


def test_sort_rules_and_script():
    # Only a header that sorts looks it, and only once the script has
    # marked its table.
    assert SORT_RULES[0].startswith("table.sorts tr.head th[data-first] {")
    assert SORT_SCRIPT.startswith("<script>\n")
    assert SORT_SCRIPT.endswith("\n</script>")
    assert 'classList.add("sorts")' in SORT_SCRIPT
    # Every section of a table sorts together, as ESPN's divisions do.
    assert 'querySelectorAll("tr.head")' in SORT_SCRIPT
    for word in ("http", "import", "fetch", "require("):
        assert word not in SORT_SCRIPT


def test_a_glossary_entry_never_splits_across_columns():
    css = style(TABS, groups=False)
    assert ".glossary li { padding: 6px 0 5px; break-inside: avoid; }" in css


def test_glossary_item_escapes_its_text():
    assert glossary_item("A&B", "Wins < Losses") == (
        "<li><b>A&amp;B:</b> Wins &lt; Losses</li>"
    )


def test_glossary_wraps_its_items():
    assert glossary(["<li>one</li>", "<li>two</li>"]) == [
        '<div class="glossary">',
        "<h3>Glossary</h3>",
        "<ul>",
        "<li>one</li>",
        "<li>two</li>",
        "</ul>",
        "</div>",
    ]


def test_document_from_doctype_to_html():
    html = document("A & B", "<style>\n</style>", ["<p>body</p>"])
    assert html == (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        "<title>A &amp; B</title>\n<style>\n</style>\n</head>\n<body>\n"
        "<p>body</p>\n</body>\n</html>\n"
    )
