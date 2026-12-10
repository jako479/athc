"""Unit tests for the PDB binary parser."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from athc import gametext
from athc.pdbtoexcel.pdb import PDB, PLAY_DATA, InvalidPDBError
from tests.unit.pdbtoexcel.conftest import (
    PASS_TYPE,
    REAL_PDB,
    RUN_TYPE,
    STAT_FIELDS,
    make_play_data,
    make_pool,
    make_record,
    make_tendency,
    write_pdb,
)

RUN = PLAY_DATA.PLAY_TYPE.RUN
PASS = PLAY_DATA.PLAY_TYPE.PASS
SPECIAL = PLAY_DATA.PLAY_TYPE.SPECIAL
DEFENSE = PLAY_DATA.PLAY_TYPE.DEFENSE
ONSIDE = PLAY_DATA.PLAY_TYPE.ONSIDE

# Every play type with no records, to `|` a test's expected keys onto.
_EMPTY: dict[PLAY_DATA.PLAY_TYPE, list[tuple[str, str]]] = {
    RUN: [],
    PASS: [],
    SPECIAL: [],
    DEFENSE: [],
    ONSIDE: [],
}


def _keys(pdb: PDB) -> dict[PLAY_DATA.PLAY_TYPE, list[tuple[str, str]]]:
    """Each play type's (team, play) keys, sorted."""
    return {t: sorted(d) for t, d in pdb.plays.items()}


def _stats(play: PLAY_DATA) -> dict[str, int]:
    """The record's non-zero stat fields."""
    return {f: int(getattr(play, f)) for f in STAT_FIELDS if getattr(play, f)}


# ── real fixture ──────────────────────────────────────────────────────────────

# Expected values below come from the 2045-2047.pdb bytes at the
# docs/formats/pdb.md offsets. The file repeats no (team, play) key and holds
# no renamed play.


@pytest.fixture(scope="module")
def real_pdb() -> PDB:
    return PDB(str(REAL_PDB))


def test_real_pdb_play_counts(real_pdb: PDB) -> None:
    """Every play record but the clock markers: 21 run and 23 pass."""
    assert {t: len(d) for t, d in real_pdb.plays.items()} == {
        RUN: 3891,
        PASS: 6589,
        SPECIAL: 328,
        DEFENSE: 8587,
        ONSIDE: 13,
    }


@pytest.mark.parametrize(
    ("play_type", "key", "stats"),
    [
        (
            RUN,
            ("New York", "ATF22spr"),
            {
                "total_yards": 113,
                "play_count": 24,
                "fumbles": 1,
                "touchdowns_offense": 3,
                "points_scored": 18,
            },
        ),
        (RUN, ("Denver", "AZ3XCBKT"), {"total_yards": -7, "play_count": 1}),
        (
            PASS,
            ("Chicago", "JJ1AarrX"),
            {
                "total_yards": 292,
                "play_count": 33,
                "completions": 16,
                "sacks": 2,
                "interceptions": 4,
                "touchdowns_offense": 1,
                "points_scored": 6,
            },
        ),
        (
            DEFENSE,
            ("Las Vegas", "LV32psT2"),
            {
                "play_count": 203,
                "sacks": 2,
                "fumbles": 1,
                "interceptions": 1,
                "touchdowns_offense": 8,
                "touchdowns_defense": 1,
                "run_plays_against": 95,
                "pass_plays_against": 108,
                "rush_yards_allowed": 447,
                "pass_yards_allowed": 638,
            },
        ),
        (
            DEFENSE,
            ("Baltimore", "KCC3prd6"),
            {
                "play_count": 20,
                "sacks": 3,
                "fumbles": 1,
                "interceptions": 2,
                "touchdowns_offense": 1,
                "run_plays_against": 1,
                "pass_plays_against": 18,
                "rush_yards_allowed": -4,
                "pass_yards_allowed": 147,
            },
        ),
    ],
    ids=["run", "run lost yards", "pass", "defense", "defense lost yards"],
)
def test_real_pdb_records(
    real_pdb: PDB,
    play_type: PLAY_DATA.PLAY_TYPE,
    key: tuple[str, str],
    stats: dict[str, int],
) -> None:
    assert _stats(real_pdb.plays[play_type][key]) == stats


def test_real_pdb_tendencies_and_samples(real_pdb: PDB) -> None:
    assert len(real_pdb.tendencies) == 23
    assert ("Pittsburgh", "SF62wish") in real_pdb.plays[RUN]
    assert ("Chicago", "KC2AFLYZ") in real_pdb.plays[PASS]
    assert ("Minnesota", "LV32rmQ2") in real_pdb.plays[DEFENSE]


# ── structure / parsing ───────────────────────────────────────────────────────


def test_invalid_data_type_raises(tmp_path: Path) -> None:
    path = tmp_path / "bad.pdb"
    path.write_bytes(bytes([9]) + bytes(256))  # a play record's body size
    with pytest.raises(InvalidPDBError) as exc:
        PDB(str(path))
    assert str(exc.value) == f"{path}: Invalid data type 0x09 at 0x0."
    assert exc.value.path == path


def test_duplicate_play_merges(tmp_path: Path) -> None:
    a = make_play_data(RUN_TYPE, "Team", "RUNPLAY", play_count=3, total_yards=12)
    b = make_play_data(RUN_TYPE, "Team", "RUNPLAY", play_count=2, total_yards=8)
    pdb = PDB(str(write_pdb(tmp_path / "dup.pdb", plays=[a, b])))
    merged = pdb.plays[RUN][("Team", "RUNPLAY")]
    assert (int(merged.play_count), int(merged.total_yards)) == (5, 20)
    assert bytes(merged) == make_play_data(
        RUN_TYPE, "Team", "RUNPLAY", play_count=5, total_yards=20
    )
    assert _keys(pdb) == _EMPTY | {RUN: [("Team", "RUNPLAY")]}
    assert pdb.warnings == []


def test_renamed_play_is_rewritten(tmp_path: Path) -> None:
    play = make_play_data(PASS_TYPE, "Team", "WR47PT01", play_count=1)
    pdb = PDB(str(write_pdb(tmp_path / "ren.pdb", plays=[play])))
    assert ("Team", "WR27PT01") in pdb.plays[PASS]
    assert ("Team", "WR47PT01") not in pdb.plays[PASS]
    assert bytes(pdb.plays[PASS][("Team", "WR27PT01")]) == make_play_data(
        PASS_TYPE, "Team", "WR27PT01", play_count=1
    )
    assert _keys(pdb) == _EMPTY | {PASS: [("Team", "WR27PT01")]}


def test_clock_plays_skipped(tmp_path: Path) -> None:
    play = make_play_data(RUN_TYPE, "Team", "RUNCLOCK", play_count=1)
    pdb = PDB(str(write_pdb(tmp_path / "clock.pdb", plays=[play])))
    assert pdb.plays[RUN] == {}


def test_accented_names_read(tmp_path: Path) -> None:
    play = make_play_data(RUN_TYPE, "Équipe", "ÉLAN01", play_count=1)
    pdb = PDB(str(write_pdb(tmp_path / "accented.pdb", plays=[play])))
    assert ("Équipe", "ÉLAN01") in pdb.plays[PLAY_DATA.PLAY_TYPE.RUN]


# "\u00e9" is byte 0xE9 in the tests' code page; with athc reading ASCII it is
# a byte outside the code page.
@pytest.mark.parametrize(
    ("team", "name", "field"),
    [("Team", "\u00e9", "play name"), ("\u00e9", "PLAY", "team name")],
)
def test_byte_outside_the_code_page_in_a_play_record_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, team: str, name: str, field: str
) -> None:
    monkeypatch.setattr(gametext, "CODEC", "ascii")
    play = make_play_data(RUN_TYPE, team, name)
    path = write_pdb(tmp_path / "bad.pdb", plays=[play])
    with pytest.raises(InvalidPDBError) as exc:
        PDB(str(path))
    assert str(exc.value) == (
        f"{path}: Play data at 0x1: {field} byte 0xe9 is not in the Windows ANSI "
        "code page."
    )


def test_byte_outside_the_code_page_in_a_tendency_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gametext, "CODEC", "ascii")
    tendency = make_tendency("\u00e9")
    path = write_pdb(tmp_path / "bad.pdb", tendencies=[tendency])
    with pytest.raises(InvalidPDBError) as exc:
        PDB(str(path))
    assert str(exc.value) == (
        f"{path}: Tendency data at 0x1: team name byte 0xe9 is not in the Windows "
        "ANSI code page."
    )


def test_play_data_iadd_and_is_valid() -> None:
    a = PLAY_DATA.from_buffer_copy(
        make_play_data(RUN_TYPE, "T", "P", play_count=3, sacks=1, interceptions=2)
    )
    a += PLAY_DATA.from_buffer_copy(
        make_play_data(RUN_TYPE, "T", "P", play_count=4, sacks=2, interceptions=1)
    )
    assert (int(a.play_count), int(a.sacks), int(a.interceptions)) == (7, 3, 3)
    assert bytes(a) == make_play_data(
        RUN_TYPE, "T", "P", play_count=7, sacks=3, interceptions=3
    )
    assert a.is_valid()
    assert not PLAY_DATA().is_valid()  # empty names


# ── convert_invalid_play_data ─────────────────────────────────────────────────


def test_convert_invalid_moves_misclassified_run_to_pass(tmp_path: Path) -> None:
    # PDB records "PASSPLAY" as a RUN, but the pool says it's a pass play.
    play = make_play_data(RUN_TYPE, "Team", "PASSPLAY", play_count=5, total_yards=-10)
    pdb = PDB(str(write_pdb(tmp_path / "mis.pdb", plays=[play])))
    pool = make_pool(
        [make_record("PASSPLAY", play_category=0x01, user_category=0x03)]
    )  # offense pass

    pdb.convert_invalid_play_data(pool)

    assert ("Team", "PASSPLAY") not in pdb.plays[RUN]
    moved = pdb.plays[PASS][("Team", "PASSPLAY")]
    assert int(moved.play_count) == 5
    assert (
        int(moved.sacks) == 5
    )  # all-negative yards on a misclassified run become sacks
    assert bytes(moved) == make_play_data(
        PASS_TYPE, "Team", "PASSPLAY", play_count=5, total_yards=-10, sacks=5
    )
    assert _keys(pdb) == _EMPTY | {PASS: [("Team", "PASSPLAY")]}


def test_invalid_records_are_warnings_not_logs(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    bad_play = make_play_data(RUN_TYPE, "Bears", "")  # no name
    bad_tendency = make_tendency("")  # no team
    path = write_pdb(tmp_path / "bad.pdb", plays=[bad_play], tendencies=[bad_tendency])
    with caplog.at_level(logging.DEBUG):
        pdb = PDB(str(path))
    assert caplog.records == []
    # The tendency's body: after the play's tag and 256-byte body, and its own tag.
    assert pdb.warnings == [
        f"{path}: Invalid play data at 0x1. Skipped.",
        f"{path}: Invalid tendency data at 0x102. Skipped.",
    ]
    assert pdb.tendencies == [] and not any(pdb.plays.values())
