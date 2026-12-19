"""The frame the standings and power index pages share, ESPN's: the style
rules, the tabs, one table per group of sections and the glossary. One
self-contained HTML document; the tabs and groups switch with CSS alone, and
one small inline script sorts the tables."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from html import escape

GROUPS = (("league", "League"), ("conference", "Conference"), ("division", "Division"))
"""The League, Conference and Division buttons: each one's key and name."""

SORT_RULES = (
    "table.sorts tr.head th[data-first] { cursor: pointer; "
    "text-decoration: underline; user-select: none; }",
    "tr.head th:focus-visible { outline: 2px solid #06c; outline-offset: -2px; }",
    "tr.head th[aria-sort]::after {",
    "  display: inline-block; margin-left: 3px; font-size: 8px;",
    "}",
    'tr.head th[aria-sort="ascending"]::after { content: "\\25B2"; }',
    'tr.head th[aria-sort="descending"]::after { content: "\\25BC"; }',
)
"""A sorting page's own rules: a header that sorts is underlined, as ESPN's
are, once the script has marked its table (`sorts`), so it never looks
clickable without it; the sorted one has an arrow after its name."""

SORT_SCRIPT = """\
<script>
document.querySelectorAll("table").forEach(function (table) {
  var sections = Array.prototype.map.call(
    table.querySelectorAll("tr.head"),
    function (head) {
      var body = head.parentNode;
      return {
        head: head,
        body: body,
        rows: Array.prototype.filter.call(body.children, function (row) {
          return row.querySelector("td.team") !== null;
        })
      };
    }
  );
  if (table.querySelector("tr.head th[data-first]") === null) {
    return;
  }
  table.classList.add("sorts");
  function value(row, column) {
    var cell = row.children[column];
    if (column === 0) {
      return cell.textContent;
    }
    return cell.dataset.sort === undefined ? null : parseFloat(cell.dataset.sort);
  }
  function sort(header, column) {
    var now = header.getAttribute("aria-sort");
    var descending = now ? now === "ascending" : header.dataset.first === "desc";
    var sign = descending ? -1 : 1;
    sections.forEach(function (section) {
      var rows = section.rows;
      var order = rows.slice().sort(function (one, other) {
        var a = value(one, column);
        var b = value(other, column);
        var result;
        if (a === null || b === null) {
          result = (a === null) - (b === null);
        } else if (column === 0) {
          result = sign * a.localeCompare(b);
        } else {
          result = sign * (a - b);
        }
        return result || rows.indexOf(one) - rows.indexOf(other);
      });
      Array.prototype.forEach.call(section.head.children, function (each, index) {
        each.removeAttribute("aria-sort");
        if (index === column) {
          each.setAttribute("aria-sort", descending ? "descending" : "ascending");
        }
      });
      order.forEach(function (row, index) {
        row.classList.toggle("alt", index % 2 === 1);
        section.body.appendChild(row);
      });
    });
  }
  sections.forEach(function (section) {
    Array.prototype.forEach.call(section.head.children, function (header, column) {
      if (header.dataset.first === undefined) {
        return;
      }
      header.addEventListener("click", function () {
        sort(header, column);
      });
      header.addEventListener("keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          sort(header, column);
        }
      });
    });
  });
});
</script>"""
"""Sorts a table when one of its sortable headers (`data-first`) is clicked,
or gets Enter or Space: every section of the table, each within itself, as
ESPN's divisions sort together; by each cell's `data-sort`, the team column by
its name; the header's `data-first` end first, the other end on its next
click. A cell without a value is always last, level rows keep the order the
page opened in, and the shading of every second row follows the new order.
It marks each table it sorts with the class `sorts`. A page puts it last in
its body."""

# ESPN's look: its font stack, header rows, shaded rows, the lines between
# column groups, the oval group buttons and the tab underline. Hidden radio
# buttons (`.pick`) switch the tabs and groups. A table is as wide as its
# columns: the team column is 165 pixels on every tab, a name too long for it
# ended in an ellipsis and shown whole on hover. A tab given a width keeps its
# tables to it: in a narrower window they shrink, down to what their columns
# need.
_TOP = """\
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
}"""
_BUTTONS = """\
.buttons {
  display: inline-flex; margin-bottom: 16px;
  border: 1px solid rgba(0, 0, 0, 0.48); border-radius: 50px;
}
.buttons label {
  padding: 0 18px; font-size: 12px; font-weight: 600; line-height: 32px;
  color: rgba(0, 0, 0, 0.72); border-radius: 50px; cursor: pointer;
}"""
_CELLS = """\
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
.cut { width: 147px; overflow: hidden; text-overflow: ellipsis; }
.team {
  padding-left: 8px; text-align: left; color: #000; border-right: 1px solid #ccc;
}
.sep { border-left: 1px solid #e1e2e3; }
.reason { padding-left: 8px; text-align: left; white-space: normal; }
tr.alt { background: rgba(0, 0, 0, 0.04); }
tr.gap td { height: 24px; padding: 0; }
sup { margin-right: 4px; font-size: 9px; line-height: 0; color: #6c6d6f; }
.seed { display: inline-block; min-width: 20px; color: #6c6d6f; }"""
_GLOSSARY = """\
.glossary { margin-top: 24px; padding-top: 8px; border-top: 1px solid #dcdddf; }
.glossary h3 {
  margin: 0; padding: 6px 0 5px; font-size: 11px; font-weight: 600;
  line-height: 12px; color: #000; text-transform: uppercase;
}
.glossary ul {
  margin: 0; padding: 0; list-style: none; columns: 3; font-size: 11px;
  line-height: 12px; color: #666;
}
.glossary li { padding: 6px 0 5px; break-inside: avoid; }
.glossary b { margin-right: 4px; font-weight: 600; color: #000; }
.glossary sup { margin-right: 0; }
</style>"""


def style(
    tabs: Sequence[tuple[str, int | None]],
    *,
    groups: bool,
    table_rules: Sequence[str] = (),
    extra: Sequence[str] = (),
) -> str:
    """The page's `<style>` block. `tabs`: each tab's key and its tables'
    width in pixels, None for a tab whose tables are as wide as their columns
    or that has none. The League, Conference
    and Division rules only with `groups`. `table_rules`: a page's own rules
    for its tables, right after their widths. `extra`: a page's own rules,
    just before the glossary's."""
    keys = [key for key, _ in tabs]
    buttons = [key for key, _ in GROUPS] if groups else []
    hidden = ["section", *(f".group-{key}" for key in buttons)]
    shown = [
        *(f".pick-{key}:checked ~ .for-{key}" for key in keys),
        *(f".pick-{key}:checked ~ .tab-{key}" for key in keys),
        *(f".pick-{key}:checked ~ .group-{key}" for key in buttons),
    ]
    current = [f".pick-{key}:checked ~ .tabs .for-{key}" for key in keys]
    picked = [f".pick-{key}:checked ~ .buttons .for-{key}" for key in buttons]
    focused = [
        *(f".pick-{key}:focus-visible ~ .tabs .for-{key}" for key in keys),
        *(f".pick-{key}:focus-visible ~ .buttons .for-{key}" for key in buttons),
    ]
    lines = [
        _TOP,
        f"{', '.join(hidden)} {{ display: none; }}",
        f"{_rule(shown)} {{ display: block; }}",
        f"{_rule(current)} {{",
        "  color: #151617; border-bottom-color: #c00;",
        "}",
    ]
    if groups:
        lines += [_BUTTONS, f"{_rule(picked)} {{ background: #121212; color: #fff; }}"]
    lines += [
        f"{_rule(focused)} {{ outline: 2px solid #06c; }}",
        "table { border-collapse: collapse; margin-bottom: 24px; font-size: 12px; }",
        *(
            f".tab-{key} table {{ width: 100%; max-width: {width}px; }}"
            for key, width in tabs
            if width is not None
        ),
        *table_rules,
        _CELLS,
        *extra,
        _GLOSSARY,
    ]
    return "\n".join(lines)


def document(title: str, style: str, body: Sequence[str]) -> str:
    """One self-contained HTML5 document, `\\n` line ends: `style` is its
    `<style>` block, `body` the lines of its body."""
    lines = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{text(title)}</title>",
        style,
        "</head>",
        "<body>",
        *body,
        "</body>",
        "</html>",
        "",
    ]
    return "\n".join(lines)


def tab_bar(
    tabs: Sequence[tuple[str, str]], headings: Mapping[str, str], first: str
) -> list[str]:
    """The top of the body: the tabs' hidden switches, `first` on, each
    tab's heading (`headings`, by key) and the row of tab names."""
    return [
        *picks("tab", "tab", tabs, first),
        *(
            f'<h1 class="for-{key}">{text(heading)}</h1>'
            for key, heading in headings.items()
        ),
        '<nav class="tabs">',
        *(
            f'<label for="tab-{key}" class="for-{key}">{name}</label>'
            for key, name in tabs
        ),
        "</nav>",
    ]


def picks(
    name: str, prefix: str, choices: Sequence[tuple[str, str]], first: str
) -> list[str]:
    """The hidden radio buttons a tab or group switch reads, `first` on."""
    return [
        f'<input type="radio" name="{name}" id="{prefix}-{key}" '
        f'class="pick pick-{key}"{" checked" if key == first else ""}>'
        for key, _ in choices
    ]


def table(
    sections: Sequence[tuple[str, Sequence[str]]],
    groups: Sequence[Sequence[str]],
    group_names: Sequence[str] | None = None,
    *,
    titles: Mapping[str, str] | None = None,
    attributes: Mapping[str, str] | None = None,
) -> list[str]:
    """One table, its columns sized by the browser: each section a header
    row and its rows' cells, every second row shaded, a gap between
    sections. With `group_names`, one name per group of columns (`""` for
    none), a row above each header row names the groups, as ESPN's power
    index does. `titles` gives a column's header a tooltip, by column name:
    what its glossary line says, as ESPN's headers show. `attributes` gives
    header cells more attributes, by column name; the team column's by its
    section's head."""
    more = attributes or {}
    tips = titles or {}
    columns = "".join(
        f"<th{cell_class(column, groups)}{_title(tips.get(column))}"
        f"{more.get(column, '')}>{text(column)}</th>"
        for column in flat(groups)
    )
    named = (
        None
        if group_names is None
        else "".join(
            f'<th class="sep" colspan="{len(group)}">{text(name)}</th>'
            for group, name in zip(groups, group_names, strict=True)
        )
    )
    span = 1 + len(flat(groups))
    lines = ["<table>"]
    for index, (head, rows) in enumerate(sections):
        lines.append("<tbody>")
        if index:
            lines.append(f'<tr class="gap"><td colspan="{span}"></td></tr>')
        if named is not None:
            lines.append(f'<tr class="groups"><th class="team"></th>{named}</tr>')
        lines.append(
            f'<tr class="head"><th class="team"{more.get(head, "")}>{text(head)}</th>'
            f"{columns}</tr>"
        )
        lines += [
            f'<tr class="alt">{row}</tr>' if number % 2 else f"<tr>{row}</tr>"
            for number, row in enumerate(rows)
        ]
        lines.append("</tbody>")
    return [*lines, "</table>"]


def sort_attributes(
    columns: Iterable[str],
    *,
    lowest_first: Collection[str] = (),
    opened: str | None = None,
) -> dict[str, str]:
    """The attributes that make each of `columns` sort, for `table`: which
    end a first click puts first (the highest, but the lowest for a column in
    `lowest_first`), a place in the tab order, and `aria-sort` on the column
    the table opens sorted by, highest first."""
    return {
        column: (
            f' data-first="{"asc" if column in lowest_first else "desc"}"'
            f' tabindex="0"{' aria-sort="descending"' if column == opened else ""}'
        )
        for column in columns
    }


def team_row(
    name: str,
    cells: Sequence[str],
    groups: Sequence[Sequence[str]],
    attributes: Sequence[str] = (),
    *,
    title: str,
) -> str:
    """A row's cells, which `table` puts in a row: the team cell, then one
    cell per column. `name` and `cells` are HTML. `attributes` gives each
    column's cell more attributes, `""` for none. `title`: the team's whole
    name, plain text, shown on hover, as the cell cuts off a long one."""
    values = "".join(
        f"<td{cell_class(column, groups)}{more}>{cell}</td>"
        for column, cell, more in zip(
            flat(groups), cells, attributes or [""] * len(cells), strict=True
        )
    )
    tip = escape(title, quote=True)
    return f'<td class="team" title="{tip}"><div class="cut">{name}</div></td>{values}'


def cell_class(column: str, groups: Sequence[Sequence[str]]) -> str:
    """A group's first column draws the line before it; REASON is text."""
    names = [
        *(["sep"] if any(group[0] == column for group in groups) else []),
        *(["reason"] if column == "REASON" else []),
    ]
    return f' class="{" ".join(names)}"' if names else ""


def flat(groups: Sequence[Sequence[str]]) -> list[str]:
    """Every column, the groups one after another."""
    return [column for group in groups for column in group]


def text(value: str) -> str:
    """`value` as HTML text."""
    return escape(value, quote=False)


def glossary_item(column: str, meaning: str) -> str:
    """One glossary line: a column and what it means."""
    return f"<li><b>{text(column)}:</b> {text(meaning)}</li>"


def glossary(items: Sequence[str]) -> list[str]:
    """A tab's glossary around its `<li>` lines."""
    return [
        '<div class="glossary">',
        "<h3>Glossary</h3>",
        "<ul>",
        *items,
        "</ul>",
        "</div>",
    ]


def _title(tip: str | None) -> str:
    """A header's tooltip as an attribute; nothing for none."""
    return "" if tip is None else f' title="{escape(tip, quote=True)}"'


def _rule(selectors: Sequence[str]) -> str:
    """The selectors of one rule, one a line."""
    return ",\n".join(selectors)
