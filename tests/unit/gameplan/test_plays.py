"""Unit tests for a gameplan's custom plays looked up at their saved paths:
`pool_path`, `find_plays` and `loaded_gameplan`, on offense and defense.

The pool and the gameplans come from the validator tests' helpers: the test
play folder is laid out as the league's is.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from athc.fbpro98_gameplan import CustomPlayRef, GamePlan, StockPlayRef
from athc.fbpro98_play import PlayFile
from athc.gameplan.plays import (
    PlayProblem,
    find_play,
    find_plays,
    loaded_gameplan,
    pool_path,
)
from athc.playpool import DefensivePlay, OffensivePlay, Play, SpecialPlay
from tests.unit.gameplan.test_validators import (
    OFF_RUN_LEFT,
    OFF_RUN_MIDDLE,
    RUN_LEFT,
    defense_gameplan,
    make_off_record,
    make_pool,
    make_record,
    offense_gameplan,
    plan_entry,
    special_record,
    with_special,
)

DEF_RUN_MIDDLE = 0x08  # defense game-category byte
SIDES = pytest.mark.parametrize("offense", [True, False], ids=["offense", "defense"])


def run_left(name: str, *, offense: bool) -> OffensivePlay | DefensivePlay:
    """A Run Left play of one side."""
    if offense:
        return make_off_record(name, user_category=OFF_RUN_LEFT)
    return make_record(name, user_category=RUN_LEFT)


def run_middle_at(saved: Play, *, offense: bool) -> OffensivePlay | DefensivePlay:
    """The Run Middle play file of one side that is where `saved` was."""
    if offense:
        file = PlayFile(saved.file_path, 0, 0x01, 0, OFF_RUN_MIDDLE, [], [])
        return OffensivePlay(saved.name, file)
    file = PlayFile(saved.file_path, 0, 0x00, 0, DEF_RUN_MIDDLE, [], [])
    return DefensivePlay(saved.name, file)


def plan(offense: bool, *records: Play) -> GamePlan:
    """A gameplan of one side holding `records` in its first normal slots."""
    return offense_gameplan(records) if offense else defense_gameplan(records)


# ── pool_path ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("saved", "inside"),
    [
        ("PNFL\\Offense\\RL\\OR45RL01.ply", "Offense\\RL\\OR45RL01.ply"),
        ("plays/Offense/RL/OR45RL01.ply", "Offense\\RL\\OR45RL01.ply"),
        ("\\PNFL\\Offense\\RL\\OR45RL01.ply", "Offense\\RL\\OR45RL01.ply"),
        ("PNFL\\OR45RL01.ply", "OR45RL01.ply"),  # one folder: the play folder
        ("OR45RL01.ply", "OR45RL01.ply"),  # no folder: kept as it is
    ],
)
def test_pool_path_drops_the_play_folders_own_name(saved: str, inside: str) -> None:
    """Whatever the name is, and whatever the pool's own folder is called."""
    assert pool_path(saved, Path("anywhere")) == inside


def test_pool_path_with_a_drive_is_inside_only_under_the_pool(tmp_path: Path) -> None:
    """A path with a drive is the file's whole path: any case, under the pool
    folder; one folder off, it names a file outside the pool."""
    pool_dir = tmp_path / "PNFL"
    saved = pool_dir / "Offense" / "RL" / "OR45RL01.ply"
    assert pool_path(str(saved), pool_dir) == "Offense\\RL\\OR45RL01.ply"
    assert pool_path(str(saved).upper(), pool_dir) == "OFFENSE\\RL\\OR45RL01.PLY"
    beside = tmp_path / "PNFL2" / "Offense" / "RL" / "OR45RL01.ply"
    assert pool_path(str(beside), pool_dir) is None
    assert pool_path(str(tmp_path / "OR45RL01.ply"), pool_dir) is None


# ── find_plays ────────────────────────────────────────────────────────────────


@SIDES
def test_find_plays_lists_normal_slots_then_special_slots(offense: bool) -> None:
    """Each custom play with its slot and the pool's play at its saved path;
    an empty slot and a stock play are not listed."""
    first, last = run_left("FIRST", offense=offense), run_left("LAST", offense=offense)
    punt = special_record("PUNT", 3, offense=offense)
    kick = special_record("KICK", 2, offense=offense)
    gp = plan(offense)
    gp.normal_plays[0] = plan_entry(first)
    gp.normal_plays[5] = StockPlayRef("STOCK", 0, 0, int(offense), 0, int(offense))
    gp.normal_plays[63] = plan_entry(last)
    gp.special_plays[2].custom = plan_entry(punt)
    gp.special_plays[1].custom = plan_entry(kick)
    found = find_plays(gp, make_pool([first, last, punt, kick]))
    assert [
        (play.ref.name, play.normal_slot, play.special_category, play.record)
        for play in found
    ] == [
        ("FIRST", 0, None, first),
        ("LAST", 63, None, last),
        ("KICK", None, 2, kick),
        ("PUNT", None, 3, punt),
    ]
    assert all(play.problem is None and play.usable for play in found)
    assert all(play.is_offense is offense for play in found)


# ── PlanPlay.problem ──────────────────────────────────────────────────────────


@SIDES
def test_problem_is_missing_when_no_play_is_at_the_path(offense: bool) -> None:
    ghost = run_left("GHOST", offense=offense)
    (found,) = find_plays(plan(offense, ghost), make_pool([]))
    assert found.problem is PlayProblem.MISSING
    assert not found.usable and found.record is None


@SIDES
def test_problem_is_unreadable_when_the_file_is_not_a_play(offense: bool) -> None:
    bad = run_left("BAD", offense=offense)
    pool = make_pool([])
    pool.add_unreadable(bad.file_path)
    (found,) = find_plays(plan(offense, bad), pool)
    assert found.problem is PlayProblem.UNREADABLE
    assert not found.usable


@SIDES
def test_problem_is_wrong_side_for_the_other_sides_file(offense: bool) -> None:
    saved = run_left("FLIP", offense=offense)
    other = run_left("FLIP", offense=not offense)
    file_bytes = other.play_file
    file = PlayFile(
        saved.file_path,
        0,
        file_bytes.play_category,
        0,
        file_bytes.user_category,
        [],
        [],
    )
    record: OffensivePlay | DefensivePlay = (
        DefensivePlay("FLIP", file) if offense else OffensivePlay("FLIP", file)
    )
    (found,) = find_plays(plan(offense, saved), make_pool([record]))
    assert found.problem is PlayProblem.WRONG_SIDE
    assert not found.usable


@SIDES
def test_problem_is_wrong_kind_before_wrong_side(offense: bool) -> None:
    """The other side's special play in a normal slot is the wrong kind first."""
    saved = run_left("KICK", offense=offense)
    side = 0x00 if offense else 0x01  # the other side's
    file = SpecialPlay("KICK", PlayFile(saved.file_path, 0, side, 2, side, [], []))
    (found,) = find_plays(plan(offense, saved), make_pool([file]))
    assert found.problem is PlayProblem.WRONG_KIND
    assert not found.usable


@SIDES
def test_changed_category_is_a_problem_but_the_play_is_usable(offense: bool) -> None:
    saved = run_left("CHANGED", offense=offense)
    file = run_middle_at(saved, offense=offense)
    (found,) = find_plays(plan(offense, saved), make_pool([file]))
    assert found.problem is PlayProblem.CATEGORY_CHANGED
    assert found.usable
    assert found.saved_category.long == "Run Left"
    assert found.file_category is not None
    assert found.file_category.long == "Run Middle"


@SIDES
def test_special_play_of_another_category_does_not_fit_its_slot(offense: bool) -> None:
    """A special slot takes a play of its own category: the Punt slot's file
    is a kickoff."""
    saved = special_record("KICK", 3, offense=offense)
    file = special_record("KICK", 2, offense=offense)  # the same path
    (found,) = find_plays(with_special(offense, 3, saved), make_pool([file]))
    assert found.problem is PlayProblem.CATEGORY_CHANGED
    assert not found.usable
    assert found.saved_category.long == ("Punt" if offense else "Punt Return")
    assert found.file_category is not None
    assert found.file_category.long == ("Kickoff" if offense else "Kick Return")


def test_find_play_takes_the_slot_it_is_told() -> None:
    """One entry, looked up as a normal play and as a special one."""
    record = make_record("RL0", user_category=RUN_LEFT)
    entry = plan_entry(record)
    pool = make_pool([record])
    normal = find_play(entry, pool, is_offense=False, normal_slot=7)
    special = find_play(entry, pool, is_offense=False, special_category=4)
    assert (normal.normal_slot, normal.special_category) == (7, None)
    assert normal.problem is None
    assert (special.normal_slot, special.special_category) == (None, 4)
    assert special.problem is PlayProblem.WRONG_KIND


# ── loaded_gameplan ───────────────────────────────────────────────────────────


@SIDES
def test_loaded_gameplan_of_a_clean_gameplan_equals_it(offense: bool) -> None:
    keep = run_left("KEEP", offense=offense)
    kick = special_record("KICK", 2, offense=offense)
    gp = plan(offense, keep)
    gp.special_plays[1].custom = plan_entry(kick)
    loaded = loaded_gameplan(gp, make_pool([keep, kick]))
    assert loaded == gp
    assert loaded is not gp


@SIDES
def test_loaded_gameplan_takes_each_normal_category_from_its_play_file(
    offense: bool,
) -> None:
    """The entry keeps its path and gets the file's three category bytes; the
    gameplan given is not changed."""
    saved = run_left("CHANGED", offense=offense)
    file = run_middle_at(saved, offense=offense)
    gp = plan(offense, saved)
    loaded = loaded_gameplan(gp, make_pool([file]))
    side, run_middle = (0x01, OFF_RUN_MIDDLE) if offense else (0x00, DEF_RUN_MIDDLE)
    assert loaded.normal_plays[0] == CustomPlayRef(
        filename="\\".join(saved.file_path.parts),
        play_category=side,
        special_category=0,
        user_category=run_middle,
    )
    assert gp.normal_plays[0] == plan_entry(saved)


@SIDES
def test_loaded_gameplan_leaves_out_normal_plays_that_cannot_be_used(
    offense: bool,
) -> None:
    """Missing, unreadable, the other side's and a special play's file each
    empty their slot; the play beside them and a stock play stay."""
    keep = run_left("KEEP", offense=offense)
    ghost = run_left("GHOST", offense=offense)
    bad = run_left("BAD", offense=offense)
    flip = run_left("FLIP", offense=offense)
    kick = run_left("KICK", offense=offense)
    other = run_left("FLIP", offense=not offense).play_file
    flipped_file = PlayFile(
        flip.file_path, 0, other.play_category, 0, other.user_category, [], []
    )
    flipped: OffensivePlay | DefensivePlay = (
        DefensivePlay("FLIP", flipped_file)
        if offense
        else OffensivePlay("FLIP", flipped_file)
    )
    side = int(offense)
    special = SpecialPlay("KICK", PlayFile(kick.file_path, 0, side, 2, side, [], []))
    pool = make_pool([keep, flipped, special])
    pool.add_unreadable(bad.file_path)
    stock = StockPlayRef("STOCK", 0, 0, side, 0, side)
    gp = plan(offense, keep, ghost, bad, flip, kick)
    gp.normal_plays[5] = stock
    loaded = loaded_gameplan(gp, pool)
    assert loaded.normal_plays[:6] == [plan_entry(keep), None, None, None, None, stock]
    assert loaded.normal_plays[6:] == [None] * 58
    assert loaded.profile_type is gp.profile_type


@SIDES
def test_loaded_gameplan_leaves_out_special_plays_that_cannot_be_used(
    offense: bool,
) -> None:
    """A custom special play that does not exist, or whose file is now of
    another special category, empties its custom slot and keeps the stock
    play; the one that fits stays."""
    gone = special_record("GONE", 2, offense=offense)
    saved = special_record("KICK", 1, offense=offense)
    punt = special_record("KICK", 3, offense=offense)  # the same path
    keep = special_record("KEEP", 4, offense=offense)
    gp = with_special(offense, 2, gone)
    side = int(offense)
    stock = StockPlayRef("STOCK2", 0, 0, side, 2, side)
    gp.special_plays[1].stock = stock
    gp.special_plays[0].custom = plan_entry(saved)
    gp.special_plays[3].custom = plan_entry(keep)
    loaded = loaded_gameplan(gp, make_pool([punt, keep]))
    assert loaded.special_plays[1].custom is None
    assert loaded.special_plays[1].stock == stock
    assert loaded.special_plays[0].custom is None
    assert loaded.special_plays[3].custom == plan_entry(keep)
    assert gp.special_plays[1].custom is not None  # the gameplan given is kept
    assert gp.special_plays[0].custom is not None
    assert [slot.stock for slot in loaded.special_plays] == [
        slot.stock for slot in gp.special_plays
    ]
