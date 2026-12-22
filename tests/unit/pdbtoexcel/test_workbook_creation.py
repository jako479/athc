"""Workbook generation tests: synthetic PDB + injected pool, read back with openpyxl."""

from __future__ import annotations

import logging
from pathlib import Path

import openpyxl
import pytest
from openpyxl.utils.cell import range_boundaries

from athc.fbpro98_play import DefensiveFront
from athc.fbpro98_play import OffensiveCategory as O
from athc.pdbtoexcel import Config, PdbWorkbookCreator
from athc.pdbtoexcel.excel_workbook import ExcelPdbWorkbook
from athc.pdbtoexcel.pdb import PDB, PLAY_DATA
from tests.conftest import PNFL_LABELS
from tests.unit.pdbtoexcel.conftest import (
    DEFENSE_TYPE,
    PASS_TYPE,
    PNFL_ORDER,
    RUN_TYPE,
    make_play_data,
    make_pool,
    make_record,
    make_tendency,
    write_pdb,
)

RUN = PLAY_DATA.PLAY_TYPE.RUN

# user_category codes: Run Left 0x05, Run Middle 0x09, Run Right 0x01.
RUN_LEFT, RUN_MIDDLE = 0x05, 0x09


def _config(**over: object) -> Config:
    base: dict[str, object] = {
        "play_path": "",
        "calculate_percentages": True,
        "include_category_worksheets": False,
        "exclude_sacks_from_pass_attempts": True,
        "category_order": PNFL_ORDER,
        "categories": PNFL_LABELS,
    }
    base.update(over)
    return Config(**base)  # type: ignore[arg-type]


def _convert(
    tmp_path: Path,
    plays,
    records,
    *,
    config=None,
    calculate_totals=False,
    tendencies=(),
    perform_calcs=True,
    out_name="out.xlsx",
) -> tuple[openpyxl.Workbook, PdbWorkbookCreator]:
    """Convert and read the workbook back, with the creator for its warnings."""
    pdb = PDB(str(write_pdb(tmp_path / "in.pdb", plays=plays, tendencies=tendencies)))
    out = tmp_path / out_name
    creator = PdbWorkbookCreator(config or _config(), make_pool(records), pdb)
    creator.create_workbook(str(out), perform_calcs, calculate_totals)
    return openpyxl.load_workbook(out), creator


def _build(tmp_path: Path, plays, records, **options) -> openpyxl.Workbook:
    return _convert(tmp_path, plays, records, **options)[0]


def _rows(ws):
    return list(ws.iter_rows(values_only=True))


def _run_play(name: str, team: str = "Bears", **stats: int) -> bytes:
    return make_play_data(RUN_TYPE, team, name, **stats)


def test_base_sheets_and_run_row(tmp_path: Path) -> None:
    play = _run_play(
        "RUN1", play_count=10, total_yards=46, fumbles=1, touchdowns_offense=2
    )
    wb = _build(
        tmp_path, [play], [make_record("RUN1", play_category=0x01, user_category=0x09)]
    )  # Run Middle
    assert {"Options", "Run Plays", "Pass Plays", "Def Plays", "Tendencies"} <= set(
        wb.sheetnames
    )
    header, data = _rows(wb["Run Plays"])[0], _rows(wb["Run Plays"])[1]
    assert header[:6] == ("Team", "Category", "Slot 1", "Slot 2", "Play", "Type")
    assert (data[0], data[1], data[4]) == ("Bears", "RM", "RUN1")
    assert not data[5]  # empty Type (no qb_run) — openpyxl reads "" as None
    assert (data[6], data[7], data[8]) == (10, 46, 4.6)  # rushes, yards, avg


def test_run_row_with_no_attempts_writes_zeros(tmp_path: Path) -> None:
    play = _run_play("RUN0", play_count=0, total_yards=0)
    record = make_record("RUN0", play_category=0x01, user_category=RUN_MIDDLE)
    config = _config(include_category_worksheets=True)
    wb = _build(tmp_path, [play], [record], config=config)
    data = _rows(wb["Run Plays"])[1]
    assert (data[6], data[8], data[10], data[12]) == (0, 0, 0, 0)  # rushes, avg, %, %
    assert _rows(wb["Run Categories"])[1][6] == 0  # Fumble %


def test_pass_row_screen_and_stats(tmp_path: Path) -> None:
    play = make_play_data(
        PASS_TYPE,
        "Jets",
        "PASS1",
        play_count=10,
        completions=6,
        sacks=2,
        total_yards=70,
    )
    record = make_record(
        "PASS1", play_category=0x01, user_category=0x03, screen=True
    )  # Pass Short Right
    data = _rows(_build(tmp_path, [play], [record])["Pass Plays"])[1]
    assert (data[1], data[4], data[5]) == ("PSR", "PASS1", "Screen")
    assert (data[6], data[7]) == (6, 8)  # comp, att (10 - 2 sacks)


def test_defense_row_front_type(tmp_path: Path) -> None:
    play = make_play_data(
        DEFENSE_TYPE,
        "Vikes",
        "DEF1",
        run_plays_against=5,
        pass_plays_against=5,
        rush_yards_allowed=10,
    )
    record = make_record(
        "DEF1",
        play_category=0x00,
        user_category=0x00,
        defensive_front=DefensiveFront.THREE_FOUR,
    )
    data = _rows(_build(tmp_path, [play], [record])["Def Plays"])[1]
    assert (data[1], data[4], data[5]) == ("RunRight", "DEF1", "3-4")
    assert data[6] == 10  # total calls (run + pass against)


def test_unlabeled_category_shows_its_game_name(tmp_path: Path) -> None:
    order = {**PNFL_ORDER, RUN: (O.RUN_LEFT, O.RAZZLE_DAZZLE_RUN)}
    play = _run_play("RDR", play_count=1, total_yards=1)
    record = make_record("RDR", play_category=0x01, user_category=0x0D)
    wb = _build(tmp_path, [play], [record], config=_config(category_order=order))
    assert _rows(wb["Run Plays"])[1][1] == "Razzle Dazzle Run"


def test_qb_run_type(tmp_path: Path) -> None:
    play = _run_play("QBD", play_count=3, total_yards=9)
    record = make_record("QBD", play_category=0x01, user_category=0x09, qb_run=True)
    assert _rows(_build(tmp_path, [play], [record])["Run Plays"])[1][5] == "QB run"


def test_skip_calcs_omits_percent_columns(tmp_path: Path) -> None:
    play = _run_play("RUN1", play_count=10, total_yards=46)
    record = make_record("RUN1", play_category=0x01, user_category=0x09)
    with_calcs = _rows(_build(tmp_path, [play], [record])["Run Plays"])[0]
    without = _rows(
        _build(tmp_path, [play], [record], perform_calcs=False)["Run Plays"]
    )[0]
    assert "Fumble %" in with_calcs and "Fumble %" not in without


def test_percent_columns_follow_the_run_not_the_setting(tmp_path: Path) -> None:
    """The caller weighs `calculate_percentages`; the workbook does as told."""
    play = _run_play("RUN1", play_count=10, total_yards=46)
    record = make_record("RUN1", play_category=0x01, user_category=0x09)
    config = _config(calculate_percentages=False)
    header = _rows(_build(tmp_path, [play], [record], config=config)["Run Plays"])[0]
    assert "Fumble %" in header


def test_totals_adds_total_stats_team(tmp_path: Path) -> None:
    plays = [
        _run_play("RUN1", play_count=10, total_yards=40),
        _run_play("RUN1", team="Jets", play_count=5, total_yards=30),
    ]
    record = make_record("RUN1", play_category=0x01, user_category=0x09)
    teams = [
        row[0]
        for row in _rows(
            _build(tmp_path, plays, [record], calculate_totals=True)["Run Plays"]
        )[1:]
    ]
    assert "Total Stats" in teams


def test_category_worksheets_when_enabled(tmp_path: Path) -> None:
    play = _run_play("RUN1", play_count=10, total_yards=40)
    record = make_record("RUN1", play_category=0x01, user_category=0x09)
    wb = _build(
        tmp_path, [play], [record], config=_config(include_category_worksheets=True)
    )
    assert "Run Categories" in wb.sheetnames
    assert _rows(wb["Run Categories"])[1][1] == "RM"


def test_special_and_unknown_plays_skipped(tmp_path: Path) -> None:
    plays = [
        _run_play("STPLAY", play_count=1),  # in pool but special
        _run_play("GHOST", play_count=1),  # not in pool
    ]
    record = make_record(
        "STPLAY", play_category=0x01, user_category=0x09, special_category=0x02
    )
    wb, creator = _convert(tmp_path, plays, [record])
    header = (
        "Team", "Category", "Slot 1", "Slot 2", "Play", "Type", "Rushes", "Yards",
        "Avg", "Fumbles", "Fumble %", "TD", "TD %",
    )  # fmt: skip
    assert _rows(wb["Run Plays"]) == [header]  # no data row
    assert creator.warnings == ["Play 'GHOST' is not in the play pool."]


def test_accented_names_reach_the_workbook(tmp_path: Path) -> None:
    plays = [make_play_data(PASS_TYPE, "Équipe", "ÉLAN01", play_count=1, total_yards=7)]
    wb = _build(tmp_path, plays, [make_record("ÉLAN01")])
    values = [c.value for ws in wb.worksheets for row in ws.iter_rows() for c in row]
    assert "Équipe" in values
    assert "ÉLAN01" in values


def test_tendencies_written(tmp_path: Path) -> None:
    wb = _build(tmp_path, [], [], tendencies=[make_tendency("Bears")])
    rows = _rows(wb["Tendencies"])
    assert len(rows) == 1 + 16  # header + 4 downs x 4 buckets
    assert rows[1][0] == "Bears"


def test_slot_column_from_gameplan(tmp_path: Path) -> None:
    from athc.fbpro98_gameplan import read_gameplan
    from tests.unit.pdbtoexcel.conftest import DATA

    plan = read_gameplan(
        str(DATA / "offense.pln")
    )  # OR45RL01 is at normal slot 0 -> "1-1"
    play = _run_play("OR45RL01", play_count=5, total_yards=20)
    pdb = PDB(str(write_pdb(tmp_path / "in.pdb", plays=[play])))
    pool = make_pool([make_record("OR45RL01", play_category=0x01, user_category=0x09)])
    out = tmp_path / "out.xlsx"
    creator = PdbWorkbookCreator(_config(), pool, pdb, pln_offense=plan)
    creator.create_workbook(str(out), True, False)
    data = _rows(openpyxl.load_workbook(out)["Run Plays"])[1]
    assert data[2] == "1-1"  # Slot 1


# ── Slot columns: each one hides by its own game plan ─────────────────────────


@pytest.mark.parametrize(
    ("slots", "hidden"),
    [
        ((False, False), (True, True)),
        ((True, False), (False, True)),
        ((False, True), (True, False)),
        ((True, True), (False, False)),
    ],
    ids=["neither", "plan 1 only", "plan 2 only", "both"],
)
def test_slot_options_by_presence(
    slots: tuple[bool, bool], hidden: tuple[bool, bool]
) -> None:
    """0, 1 or 2 plans, and Slot 2 visible with plan 2 alone."""
    options = tuple(ExcelPdbWorkbook._slot_options(slots, index) for index in (1, 2))
    assert options == tuple({"hidden": True} if h else None for h in hidden)


def _hidden(ws, column: int) -> bool:
    # openpyxl keys a column range by its first letter; check every range.
    return any(
        dim.hidden and dim.min <= column <= dim.max
        for dim in ws.column_dimensions.values()
    )


def test_second_plan_alone_shows_slot_2(tmp_path: Path) -> None:
    from athc.fbpro98_gameplan import read_gameplan
    from tests.unit.pdbtoexcel.conftest import DATA

    plan = read_gameplan(str(DATA / "offense.pln"))  # OR45RL01 at slot 0: "1-1"
    play = _run_play("OR45RL01", play_count=5, total_yards=20)
    pdb = PDB(str(write_pdb(tmp_path / "in.pdb", plays=[play])))
    pool = make_pool([make_record("OR45RL01", play_category=0x01, user_category=0x09)])
    out = tmp_path / "out.xlsx"
    creator = PdbWorkbookCreator(_config(), pool, pdb, pln_offense_2=plan)
    creator.create_workbook(str(out), True, False)
    ws = openpyxl.load_workbook(out)["Run Plays"]
    assert (_hidden(ws, 3), _hidden(ws, 4)) == (True, False)
    assert _rows(ws)[1][2:4] == (None, "1-1")  # openpyxl reads "" as None


# ── category order ────────────────────────────────────────────────────────────


def test_options_sheet_lists_the_order_by_label(tmp_path: Path) -> None:
    ws = _build(tmp_path, [], [])["Options"]
    # The heading names the two files the order can come from.
    assert ws["H1"].value == "CATEGORY ORDER (from athc.toml or league.toml)"
    column = lambda col: [  # noqa: E731
        ws.cell(row=r, column=col).value for r in range(3, 3 + 10)
    ]
    assert column(8)[:4] == ["RL", "RM", "RR", "GLR"] and column(8)[4] is None
    assert column(9)[:9] == [
        "PSL", "PSM", "PSR", "PML", "PMM", "PMR", "PLR", "PRD", "GLP",
    ]  # fmt: skip
    assert column(10) == [
        "RunLeft", "RunMiddle", "RunRight", "RunDazzle", "PassShort",
        "PassMedium", "PassLong", "PassDazzle", "GLrun", "GLpass",
    ]  # fmt: skip


@pytest.mark.parametrize(
    ("name", "header", "labels"),
    [
        ("RunCategoryOrder", "RUN", ["RL", "RM", "RR", "GLR"]),
        (
            "PassCategoryOrder",
            "PASS",
            ["PSL", "PSM", "PSR", "PML", "PMM", "PMR", "PLR", "PRD", "GLP"],
        ),
        (
            "DefenseCategoryOrder",
            "DEFENSE",
            [
                "RunLeft", "RunMiddle", "RunRight", "RunDazzle", "PassShort",
                "PassMedium", "PassLong", "PassDazzle", "GLrun", "GLpass",
            ],
        ),
    ],
)  # fmt: skip
def test_category_order_name_covers_its_list(
    tmp_path: Path, name: str, header: str, labels: list[str]
) -> None:
    """The name spans the list exactly: its header sits just above, an empty
    cell just below."""
    wb = _build(tmp_path, [], [])
    ((sheet, ref),) = wb.defined_names[name].destinations
    ws = wb[sheet]
    column, first, last_column, last = range_boundaries(ref)
    assert column and first and last  # a cell range, not a whole row or column
    assert sheet == "Options" and column == last_column
    assert [ws.cell(row=r, column=column).value for r in range(first, last + 1)] == (
        labels
    )
    assert ws.cell(row=first - 1, column=column).value == header
    assert ws.cell(row=last + 1, column=column).value is None


def test_highlight_option_is_a_yes_no_list_set_to_yes(tmp_path: Path) -> None:
    wb = _build(tmp_path, [], [])
    ((sheet, ref),) = wb.defined_names["HighlightSelectedRow"].destinations
    assert (sheet, ref) == ("Options", "$B$3")
    ws = wb["Options"]
    assert ws["B2"].value == "Highlight Selected Row"
    assert ws["B3"].value == "Yes"
    (validation,) = ws.data_validations.dataValidation
    assert str(validation.sqref) == "B3"
    assert (validation.type, validation.formula1) == ("list", '"Yes,No"')
    assert ws["C3"].value == '      (when "Yes", hold [Ctrl] to paste data)'


def test_options_sheet_shows_a_multi_column_sort_example(tmp_path: Path) -> None:
    """A heading, the rule, then one numbered step per row, under the notes."""
    ws = _build(tmp_path, [], [])["Options"]
    assert ws["L5"].value is None  # a blank row after the notes
    assert [ws.cell(row=row, column=12).value for row in range(6, 12)] == [
        "EXAMPLE: SORT BY TEAM, THEN CATEGORY, THEN YARDS",
        "Double-click the columns in reverse order; the last one is the main sort.",
        "1. Double-click Yards until the most yards are on top.",
        "2. Double-click Category.",
        "3. Double-click Team.",
        None,
    ]


def test_highlight_rule_reads_the_option(tmp_path: Path) -> None:
    """The selected row is outlined while the Options sheet's option says Yes;
    the VBA recalculates on each selection so the rule sees the new row."""
    wb = _build(tmp_path, [], [], out_name="out.xlsm")
    for name in ("Run Plays", "Pass Plays", "Def Plays", "Tendencies"):
        rules = [r for cf in wb[name].conditional_formatting for r in cf.rules]
        assert [r.formula for r in rules] == [
            ['AND(CELL("row")=ROW(), INDIRECT("HighlightSelectedRow")="Yes")']
        ], name


def test_rows_follow_the_category_order(tmp_path: Path) -> None:
    # PDB order and alphabetical order both put RM first; the league order says RL.
    plays = [
        _run_play("A-RM", play_count=1, total_yards=1),
        _run_play("B-RL", play_count=1, total_yards=1),
    ]
    records = [
        make_record("A-RM", play_category=0x01, user_category=RUN_MIDDLE),
        make_record("B-RL", play_category=0x01, user_category=RUN_LEFT),
    ]
    names = [row[4] for row in _rows(_build(tmp_path, plays, records)["Run Plays"])[1:]]
    assert names == ["B-RL", "A-RM"]


def test_unlisted_category_is_left_out(tmp_path: Path) -> None:
    order = {**PNFL_ORDER, RUN: (O.RUN_LEFT,)}
    plays = [
        _run_play("RL1", play_count=1, total_yards=1),
        _run_play("RM1", play_count=1, total_yards=1),
    ]
    records = [
        make_record("RL1", play_category=0x01, user_category=RUN_LEFT),
        make_record("RM1", play_category=0x01, user_category=RUN_MIDDLE),
    ]
    wb = _build(tmp_path, plays, records, config=_config(category_order=order))
    assert [row[4] for row in _rows(wb["Run Plays"])[1:]] == ["RL1"]


# ── deleted plays ─────────────────────────────────────────────────────────────


def test_deleted_play_is_skipped_quietly(tmp_path: Path) -> None:
    config = _config(deleted_plays=frozenset({"GHOST"}))
    plays = [_run_play("ghost", play_count=1), _run_play("ghost", team="Jets")]
    wb, creator = _convert(tmp_path, plays, [], config=config)
    assert len(_rows(wb["Run Plays"])) == 1  # header only
    assert creator.warnings == []


def test_deleted_play_still_in_the_pool_is_skipped_with_a_warning(
    tmp_path: Path,
) -> None:
    # Matched case-insensitively; the warning keeps the spelling from the file.
    config = _config(deleted_plays=frozenset({"run1"}))
    record = make_record("RUN1", play_category=0x01, user_category=RUN_MIDDLE)
    plays = [_run_play("RUN1", play_count=1), _run_play("RUN1", team="Jets")]
    wb, creator = _convert(
        tmp_path, plays, [record], config=config, calculate_totals=True
    )
    assert len(_rows(wb["Run Plays"])) == 1
    assert creator.warnings == [
        "athc.toml: 'run1' is listed in [convert-pdb] deleted_plays but is in the "
        "play pool. Its stats are skipped."
    ]


# ── warnings and progress come back as values; nothing is logged ──────────────


def test_warnings_are_returned_not_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    plays = [_run_play("RUN1", play_count=1), _run_play("GHOST", play_count=1)]
    record = make_record("RUN1", play_category=0x01, user_category=RUN_MIDDLE)
    pdb = PDB(str(write_pdb(tmp_path / "in.pdb", plays=plays)))
    creator = PdbWorkbookCreator(_config(), make_pool([record]), pdb)
    out = tmp_path / "w.xlsx"
    said: list[str] = []
    with caplog.at_level(logging.DEBUG):
        rows = creator.create_workbook(str(out), True, True, progress=said.append)
    assert caplog.records == []
    assert said == [f"Creating {out}"]
    assert creator.warnings == ["Play 'GHOST' is not in the play pool."]
    assert rows == 1


# ── filters cover every data row ──────────────────────────────────────────────

FILTERED_SHEETS = (
    "Run Plays",
    "Pass Plays",
    "Def Plays",
    "Tendencies",
    "Run Categories",
    "Pass Categories",
    "Def Categories",
)


def _filter_refs(wb: openpyxl.Workbook) -> dict[str, str | None]:
    return {name: wb[name].auto_filter.ref for name in FILTERED_SHEETS}


def test_filters_run_from_the_header_to_the_last_row(tmp_path: Path) -> None:
    plays = [
        _run_play("RUN1", play_count=1, total_yards=1),
        _run_play("RUN1", team="Jets", play_count=1, total_yards=1),
        make_play_data(PASS_TYPE, "Jets", "PASS1", play_count=1),
        make_play_data(DEFENSE_TYPE, "Vikes", "DEF1", run_plays_against=1),
    ]
    records = [
        make_record("RUN1", play_category=0x01, user_category=RUN_MIDDLE),
        make_record("PASS1", play_category=0x01, user_category=0x03),
        make_record("DEF1", play_category=0x00, user_category=0x00),
    ]
    config = _config(include_category_worksheets=True)
    tendencies = [make_tendency("Bears")]  # 16 rows: 4 downs x 4 buckets
    wb = _build(tmp_path, plays, records, config=config, tendencies=tendencies)
    assert _filter_refs(wb) == {
        "Run Plays": "A1:D3",
        "Pass Plays": "A1:D2",
        "Def Plays": "A1:D2",
        "Tendencies": "A1:B17",
        "Run Categories": "A1:B3",
        "Pass Categories": "A1:B2",
        "Def Categories": "A1:B2",
    }


def test_filters_stay_on_the_header_of_an_empty_sheet(tmp_path: Path) -> None:
    config = _config(include_category_worksheets=True)
    assert _filter_refs(_build(tmp_path, [], [], config=config)) == {
        "Run Plays": "A1:D1",
        "Pass Plays": "A1:D1",
        "Def Plays": "A1:D1",
        "Tendencies": "A1:B1",
        "Run Categories": "A1:B1",
        "Pass Categories": "A1:B1",
        "Def Categories": "A1:B1",
    }
