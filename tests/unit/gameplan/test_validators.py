"""Unit tests for gameplan validators: counts and their limits, allowed
categories, attribute caps, duplicates, special categories, and each message.

Each side has its own harness; offense gameplans also carry the two stock clock
plays every offense gameplan has. A gameplan's slots hold the pool's plays, and
the validator reads each play's category and typed attributes (the defensive
front, QB run, rollout, pass logic) from its pool record.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from fractions import Fraction
from pathlib import Path

import pytest

from athc.fbpro98_gameplan import GamePlan, PlayRef, ProfileType
from athc.fbpro98_gameplan.model import CustomPlayRef, SpecialSlot, StockPlayRef
from athc.fbpro98_play import DefensiveFront, PlayFile, resolve_category
from athc.gameplan import RuleName, RuleViolation, validate_gameplan
from athc.gameplan.rules import DefenseCategoryRule, OffenseCategoryRule, Rules
from athc.playpool import (
    DefensivePlay,
    OffensivePlay,
    PassLogic,
    Play,
    PlayPool,
    SpecialPlay,
)
from tests.conftest import PNFL_LABELS

RUN_LEFT = 0x04  # defense game-category byte
PASS_SHORT = 0x02
USER_SPECIFIC = 0xFE

# Offense game-category bytes (user_category -> category name).
OFF_RUN_MIDDLE = 0x09
OFF_RUN_RIGHT = 0x01
OFF_PASS_SHORT_RIGHT = 0x03
OFF_PASS_MEDIUM_RIGHT = 0x13


# The test play folder, laid out as the league lays out its own: a play is in
# its side's folder, then its category's (`PNFL/Defense/RunLeft/RL0.ply`); a
# special play is in `Special`.
POOL = Path("PNFL")


def play_file(
    name: str, play_category: int, user_category: int, special_category: int = 0
) -> PlayFile:
    """A play file where the league keeps a play of its side and category."""
    if special_category:
        folder = POOL / "Special"
    else:
        side = "Offense" if play_category % 2 else "Defense"
        category = resolve_category(play_category, 0, user_category)
        folder = POOL / side / PNFL_LABELS.label(category)
    return PlayFile(
        folder / f"{name}.ply",
        0,
        play_category,
        special_category,
        user_category,
        [],
        [],
    )


def make_record(
    name: str, *, user_category: int, front: DefensiveFront | None = None
) -> DefensivePlay:
    return DefensivePlay(
        name, play_file(name, 0x00, user_category), defensive_front=front
    )


def make_pool(
    records: Iterable[OffensivePlay | DefensivePlay | SpecialPlay],
) -> PlayPool:
    pool = PlayPool(POOL)
    for record in records:
        pool.add(record)
    return pool


def plan_entry(record: Play) -> CustomPlayRef:
    """The slot entry a gameplan holds for `record`: its category bytes, and
    its path from the play folder's own name on, as a game plan saves it."""
    file = record.play_file
    return CustomPlayRef(
        filename="\\".join(file.file_path.parts),
        play_category=file.play_category,
        special_category=file.special_category,
        user_category=file.user_category,
    )


def empty_specials() -> list[SpecialSlot]:
    return [SpecialSlot() for _ in range(GamePlan.NUMBER_SPECIAL_CATEGORIES)]


def defense_gameplan(records: Sequence[Play]) -> GamePlan:
    """A defense gameplan holding `records` in its first normal slots."""
    return defense_gameplan_at(dict(enumerate(records)))


def defense_gameplan_at(slots: Mapping[int, Play]) -> GamePlan:
    """A defense gameplan with a play in each given 0-based normal slot."""
    normal: list[PlayRef | None] = [None] * GamePlan.NUMBER_NORMAL_PLAYS
    for slot, record in slots.items():
        normal[slot] = plan_entry(record)
    return GamePlan(
        profile_type=ProfileType.DEFENSE,
        normal_plays=normal,
        special_plays=empty_specials(),
    )


def fired(gp: GamePlan, rules: Rules, pool: PlayPool) -> set[RuleName]:
    return {v.rule_name for v in validate_gameplan(gp, rules, pool)}


def run_left(count: int) -> tuple[PlayPool, GamePlan]:
    """`count` Run Left plays, in the pool and in a defense gameplan."""
    records = [make_record(f"RL{i}", user_category=RUN_LEFT) for i in range(count)]
    return make_pool(records), defense_gameplan(records)


def pass_short(fronts: Sequence[DefensiveFront]) -> tuple[PlayPool, GamePlan]:
    """One Pass Short play per front, in the pool and in a defense gameplan."""
    records = [
        make_record(f"PS{i}", user_category=PASS_SHORT, front=front)
        for i, front in enumerate(fronts)
    ]
    return make_pool(records), defense_gameplan(records)


# ── max_count ─────────────────────────────────────────────────────────────────


def test_max_count_fires() -> None:
    """One past the cap: 3 plays over a cap of 2."""
    pool, gp = run_left(3)
    rules = Rules(
        defense_categories={
            "Run Left": DefenseCategoryRule(required=False, min_count=1, max_count=2)
        }
    )
    assert validate_gameplan(gp, rules, pool) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_COUNT,
            "Run Left",
            "3 plays; allows at most 2.",
        ),
    )


def test_max_count_clean_at_limit() -> None:
    pool, gp = run_left(2)
    rules = Rules(
        defense_categories={
            "Run Left": DefenseCategoryRule(required=False, min_count=1, max_count=2)
        }
    )
    assert validate_gameplan(gp, rules, pool) == ()


def test_max_count_of_zero_fires() -> None:
    """The lowest cap: one play is one past it."""
    pool, gp = run_left(1)
    rules = Rules(defense_categories={"Run Left": DefenseCategoryRule(max_count=0)})
    assert validate_gameplan(gp, rules, pool) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_COUNT,
            "Run Left",
            "1 play; allows at most 0.",
        ),
    )


# ── allowed categories ────────────────────────────────────────────────────────


def test_not_allowed_names_the_category() -> None:
    records = [make_record("US1", user_category=USER_SPECIFIC)]
    rules = Rules(allowed_defensive_categories=frozenset({"Run Left"}))
    assert validate_gameplan(defense_gameplan(records), rules, make_pool(records)) == (
        RuleViolation(
            RuleName.CATEGORY_NOT_ALLOWED,
            "User Specific",
            "Not allowed; has 1 play.",
        ),
    )


def test_not_allowed_reports_categories_in_name_order() -> None:
    records = [
        make_record("US1", user_category=USER_SPECIFIC),
        make_record("PS1", user_category=PASS_SHORT),
    ]
    rules = Rules(allowed_defensive_categories=frozenset({"Run Left"}))
    violations = validate_gameplan(defense_gameplan(records), rules, make_pool(records))
    assert [v.subject for v in violations] == ["Pass Short", "User Specific"]


def test_allowed_clean_when_every_category_is_allowed() -> None:
    pool, gp = run_left(1)
    rules = Rules(allowed_defensive_categories=frozenset({"Run Left"}))
    assert RuleName.CATEGORY_NOT_ALLOWED not in fired(gp, rules, pool)


def test_allowed_empty_is_not_enforced() -> None:
    records = [make_record("US1", user_category=USER_SPECIFIC)]
    gp = defense_gameplan(records)
    assert RuleName.CATEGORY_NOT_ALLOWED not in fired(gp, Rules(), make_pool(records))


# ── 2-DL front cap (typed playpool attribute) ─────────────────────────────────


def test_two_dl_cap_fires() -> None:
    pool, gp = pass_short([DefensiveFront.TWO_DL, DefensiveFront.TWO_DL])
    rules = Rules(
        defense_categories={
            "Pass Short": DefenseCategoryRule(
                required=False, min_count=1, max_two_dl_ratio=Fraction(1, 2)
            )
        }
    )
    assert validate_gameplan(gp, rules, pool) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_TWO_DL,
            "Pass Short",
            "2 of 2 2-DL plays; allows at most 1.",
        ),
    )


def test_two_dl_percent_cap_shows_allowed_plays() -> None:
    """2 of 3 is over 50%; the message gives the plays the cap allows, 1."""
    pool, gp = pass_short(
        [DefensiveFront.TWO_DL, DefensiveFront.TWO_DL, DefensiveFront.THREE_FOUR]
    )
    rules = Rules(
        defense_categories={"Pass Short": DefenseCategoryRule(max_two_dl_percent=50)}
    )
    assert validate_gameplan(gp, rules, pool) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_TWO_DL,
            "Pass Short",
            "2 of 3 2-DL plays; allows at most 1.",
        ),
    )


def test_two_dl_cap_clean_with_other_front() -> None:
    """1 of 2 is exactly the 1/2 cap."""
    pool, gp = pass_short([DefensiveFront.TWO_DL, DefensiveFront.THREE_FOUR])
    rules = Rules(
        defense_categories={
            "Pass Short": DefenseCategoryRule(
                required=False, min_count=1, max_two_dl_ratio=Fraction(1, 2)
            )
        }
    )
    assert validate_gameplan(gp, rules, pool) == ()


# Each cap form at its lowest value.
ZERO_CAPS = {
    "count": DefenseCategoryRule(max_two_dl_count=0),
    "ratio": DefenseCategoryRule(max_two_dl_ratio=Fraction(0)),
    "percent": DefenseCategoryRule(max_two_dl_percent=0),
}


@pytest.mark.parametrize("form", ZERO_CAPS)
def test_two_dl_cap_of_zero_fires(form: str) -> None:
    """The lowest cap: one 2-DL play is one past it, and no play is allowed."""
    rule = ZERO_CAPS[form]
    pool, gp = pass_short([DefensiveFront.TWO_DL])
    rules = Rules(defense_categories={"Pass Short": rule})
    assert validate_gameplan(gp, rules, pool) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_TWO_DL,
            "Pass Short",
            "1 of 1 2-DL plays; allows at most 0.",
        ),
    )


@pytest.mark.parametrize("form", ZERO_CAPS)
def test_two_dl_cap_of_zero_clean_without_a_two_dl_play(form: str) -> None:
    rule = ZERO_CAPS[form]
    pool, gp = pass_short([DefensiveFront.THREE_FOUR])
    rules = Rules(defense_categories={"Pass Short": rule})
    assert validate_gameplan(gp, rules, pool) == ()


@pytest.mark.parametrize(
    "rule",
    [
        DefenseCategoryRule(max_two_dl_ratio=Fraction(1)),
        DefenseCategoryRule(max_two_dl_percent=100),
    ],
    ids=["ratio", "percent"],
)
def test_two_dl_cap_at_its_highest_allows_every_play(rule: DefenseCategoryRule) -> None:
    """The highest cap (1, 100%) allows a category of nothing but 2-DL plays."""
    pool, gp = pass_short([DefensiveFront.TWO_DL, DefensiveFront.TWO_DL])
    rules = Rules(defense_categories={"Pass Short": rule})
    assert validate_gameplan(gp, rules, pool) == ()


# ── all issues reported together ──────────────────────────────────────────────


def test_all_issues_reported_including_not_allowed() -> None:
    """One validate_gameplan reports every issue: each category rule in turn,
    then the categories not allowed. An empty required category is reported
    once, not also as short of its minimum."""
    records = [
        make_record("US1", user_category=USER_SPECIFIC),
        make_record("RL0", user_category=RUN_LEFT),
        make_record("RL1", user_category=RUN_LEFT),
        make_record("RL2", user_category=RUN_LEFT),
    ]
    rules = Rules(
        allowed_defensive_categories=frozenset({"Run Left", "Pass Short"}),
        defense_categories={
            "Run Left": DefenseCategoryRule(required=False, min_count=1, max_count=2),
            "Pass Short": DefenseCategoryRule(required=True, min_count=6),
        },
    )
    assert validate_gameplan(defense_gameplan(records), rules, make_pool(records)) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_COUNT,
            "Run Left",
            "3 plays; allows at most 2.",
        ),
        RuleViolation(
            RuleName.CATEGORY_REQUIRED,
            "Pass Short",
            "Required, but has no plays.",
        ),
        RuleViolation(
            RuleName.CATEGORY_NOT_ALLOWED,
            "User Specific",
            "Not allowed; has 1 play.",
        ),
    )


# ── min_count ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("required", [True, False], ids=["required", "optional"])
def test_min_count_fires(required: bool) -> None:
    """One below the minimum: 2 plays for a minimum of 3. An optional category
    that has plays must still reach its minimum."""
    pool, gp = run_left(2)
    rules = Rules(
        defense_categories={
            "Run Left": DefenseCategoryRule(required=required, min_count=3)
        }
    )
    assert validate_gameplan(gp, rules, pool) == (
        RuleViolation(
            RuleName.CATEGORY_MIN_COUNT,
            "Run Left",
            "2 plays; requires at least 3.",
        ),
    )


def test_min_count_clean_at_limit() -> None:
    pool, gp = run_left(3)
    rules = Rules(
        defense_categories={"Run Left": DefenseCategoryRule(required=True, min_count=3)}
    )
    assert validate_gameplan(gp, rules, pool) == ()


def test_defense_required_names_the_category() -> None:
    gp = defense_gameplan([])
    rules = Rules(defense_categories={"Pass Short": DefenseCategoryRule(required=True)})
    assert validate_gameplan(gp, rules, make_pool([])) == (
        RuleViolation(
            RuleName.CATEGORY_REQUIRED,
            "Pass Short",
            "Required, but has no plays.",
        ),
    )


def test_min_count_not_checked_when_category_empty() -> None:
    """An optional category with no plays trips neither min_count nor required."""
    gp = defense_gameplan([])
    rules = Rules(
        defense_categories={
            "Run Left": DefenseCategoryRule(required=False, min_count=5)
        }
    )
    assert validate_gameplan(gp, rules, make_pool([])) == ()


# ── play resolution ───────────────────────────────────────────────────────────


def test_unresolved_play_message_names_the_play_and_its_slot() -> None:
    ghost = make_record("GHOST", user_category=RUN_LEFT)  # never added to the pool
    gp = defense_gameplan([ghost])
    assert validate_gameplan(gp, Rules(), make_pool([])) == (
        RuleViolation(
            RuleName.UNRESOLVED_PLAY,
            "GHOST",
            "In slot 1 (1-1), but PNFL\\Defense\\RunLeft\\GHOST.ply does not exist.",
        ),
    )


def test_offense_unresolved_play_names_its_saved_path() -> None:
    """Slot 64, the last one."""
    ghost = make_off_record("GHOST", user_category=OFF_RUN_MIDDLE)
    gp = offense_gameplan([])
    gp.normal_plays[63] = plan_entry(ghost)
    assert validate_gameplan(gp, Rules(), make_pool([])) == (
        RuleViolation(
            RuleName.UNRESOLVED_PLAY,
            "GHOST",
            "In slot 64 (16-4), but PNFL\\Offense\\RM\\GHOST.ply does not exist.",
        ),
    )


def at(record: Play, *folders: str) -> CustomPlayRef:
    """`record`'s gameplan entry, saved as being in `folders` of the play
    folder instead of where its file is."""
    entry = plan_entry(record)
    entry.filename = "\\".join(("PNFL", *folders, f"{record.name}.ply"))
    return entry


def defense_plan_of(*entries: PlayRef) -> GamePlan:
    """A defense gameplan holding `entries` in its first normal slots."""
    gp = defense_gameplan([])
    gp.normal_plays[: len(entries)] = entries
    return gp


def offense_plan_of(*entries: PlayRef) -> GamePlan:
    """An offense gameplan holding `entries` in its first normal slots."""
    gp = offense_gameplan([])
    gp.normal_plays[: len(entries)] = entries
    return gp


def test_play_is_looked_up_only_where_the_gameplan_says() -> None:
    """MOVED is in the pool, in RunLeft, but the gameplan saved it in
    RunMiddle: it is not looked for by name."""
    moved = make_record("MOVED", user_category=RUN_LEFT)
    gp = defense_plan_of(at(moved, "Defense", "RunMiddle"))
    assert validate_gameplan(gp, Rules(), make_pool([moved])) == (
        RuleViolation(
            RuleName.UNRESOLVED_PLAY,
            "MOVED",
            "In slot 1 (1-1), but PNFL\\Defense\\RunMiddle\\MOVED.ply does not exist.",
        ),
    )


@pytest.mark.parametrize("folder", ["PNFL", "pnfl", "PLAYS", "Anything Else"])
def test_play_folders_own_name_is_not_checked(folder: str) -> None:
    """The saved path starts with the play folder's name; any name does, since
    only the path inside the folder is looked up."""
    record = make_record("RL0", user_category=RUN_LEFT)
    entry = plan_entry(record)
    entry.filename = f"{folder}\\Defense\\RunLeft\\RL0.ply"
    gp = defense_plan_of(entry)
    assert validate_gameplan(gp, Rules(), make_pool([record])) == ()


def test_saved_path_is_matched_without_case() -> None:
    record = make_record("RL0", user_category=RUN_LEFT)
    entry = plan_entry(record)
    entry.filename = "PNFL\\DEFENSE\\RUNLEFT\\RL0.PLY"
    assert validate_gameplan(defense_plan_of(entry), Rules(), make_pool([record])) == ()


def test_saved_path_with_no_folder_is_the_play_folder_itself() -> None:
    """A bare file name is looked up in the play folder, not in its subfolders."""
    top = DefensivePlay("TOP", PlayFile(POOL / "TOP.ply", 0, 0x00, 0, RUN_LEFT, [], []))
    deep = make_record("DEEP", user_category=RUN_LEFT)
    entries = []
    for record in (top, deep):
        entry = plan_entry(record)
        entry.filename = f"{record.name}.ply"
        entries.append(entry)
    gp = defense_plan_of(*entries)
    assert validate_gameplan(gp, Rules(), make_pool([top, deep])) == (
        RuleViolation(
            RuleName.UNRESOLVED_PLAY,
            "DEEP",
            "In slot 2 (1-2), but DEEP.ply does not exist.",
        ),
    )


def test_saved_path_with_a_drive_is_the_files_whole_path() -> None:
    """A path with a drive is not relative to the game folder (pln.md 2.3):
    the play is in the pool when that file is under the play folder, wherever
    the folder is, and does not exist when it is anywhere else."""
    inside = make_record("IN", user_category=RUN_LEFT)
    outside = make_record("OUT", user_category=RUN_LEFT)
    here = plan_entry(inside)
    here.filename = str(POOL.resolve() / "Defense" / "RunLeft" / "IN.ply")
    there = plan_entry(outside)
    there.filename = "Q:\\Elsewhere\\PNFL\\Defense\\RunLeft\\OUT.ply"
    gp = defense_plan_of(here, there)
    assert validate_gameplan(gp, Rules(), make_pool([inside, outside])) == (
        RuleViolation(
            RuleName.UNRESOLVED_PLAY,
            "OUT",
            "In slot 2 (1-2), "
            "but Q:\\Elsewhere\\PNFL\\Defense\\RunLeft\\OUT.ply does not exist.",
        ),
    )


def test_unreadable_play_file_cannot_be_read() -> None:
    """A file is at the saved path, but it is not a play: not `does not
    exist`."""
    bad = make_record("BAD", user_category=RUN_LEFT)
    pool = make_pool([])
    pool.add_unreadable(bad.file_path)
    assert validate_gameplan(defense_gameplan([bad]), Rules(), pool) == (
        RuleViolation(
            RuleName.UNRESOLVED_PLAY,
            "BAD",
            "In slot 1 (1-1), but PNFL\\Defense\\RunLeft\\BAD.ply cannot be read.",
        ),
    )


def test_stock_play_in_a_normal_slot_is_not_in_the_play_pool() -> None:
    """A stock play has no file, whatever the pool holds under its name."""
    rl0 = make_record("RL0", user_category=RUN_LEFT)
    gp = defense_plan_of(StockPlayRef("RL0", 0, 0, 0x00, 0, RUN_LEFT))
    assert validate_gameplan(gp, Rules(), make_pool([rl0])) == (
        RuleViolation(
            RuleName.UNRESOLVED_PLAY,
            "RL0",
            "In slot 1 (1-1) but not in the play pool.",
        ),
    )


# ── a play file that no longer fits its slot ──────────────────────────────────

OFF_RUN_LEFT = 0x05  # offense game-category byte
DEF_RUN_MIDDLE = 0x08  # defense game-category byte


def test_defensive_play_file_in_an_offense_gameplan() -> None:
    """The gameplan saved an offensive Run Left; the file there is defensive."""
    saved = make_off_record("FLIP", user_category=OFF_RUN_LEFT)
    file = DefensivePlay(
        "FLIP", PlayFile(saved.file_path, 0, 0x00, 0, RUN_LEFT, [], [])
    )
    gp = offense_gameplan([saved])
    assert validate_gameplan(gp, Rules(), make_pool([file])) == (
        RuleViolation(
            RuleName.UNUSABLE_PLAY,
            "FLIP",
            "In slot 1 (1-1), but it is a defensive play.",
        ),
    )


def test_offensive_play_file_in_a_defense_gameplan() -> None:
    saved = make_record("FLIP", user_category=RUN_LEFT)
    file = OffensivePlay(
        "FLIP", PlayFile(saved.file_path, 0, 0x01, 0, OFF_RUN_LEFT, [], [])
    )
    gp = defense_gameplan([saved])
    assert validate_gameplan(gp, Rules(), make_pool([file])) == (
        RuleViolation(
            RuleName.UNUSABLE_PLAY,
            "FLIP",
            "In slot 1 (1-1), but it is an offensive play.",
        ),
    )


@pytest.mark.parametrize("offense", [True, False], ids=["offense", "defense"])
def test_special_play_file_in_a_normal_slot(offense: bool) -> None:
    """The file there is now a special play of the gameplan's own side."""
    if offense:
        saved: Play = make_off_record("KICK", user_category=OFF_RUN_LEFT)
        gp = offense_gameplan([saved])
    else:
        saved = make_record("KICK", user_category=RUN_LEFT)
        gp = defense_gameplan([saved])
    side = 0x01 if offense else 0x00
    file = SpecialPlay("KICK", PlayFile(saved.file_path, 0, side, 2, side, [], []))
    assert validate_gameplan(gp, Rules(), make_pool([file])) == (
        RuleViolation(
            RuleName.UNUSABLE_PLAY,
            "KICK",
            "In slot 1 (1-1), but it is a special play.",
        ),
    )


def test_play_that_cannot_be_used_counts_toward_no_category() -> None:
    """The defensive file's Run Left is not the offense's: the required
    category has no plays."""
    saved = make_off_record("FLIP", user_category=OFF_RUN_LEFT)
    file = DefensivePlay(
        "FLIP", PlayFile(saved.file_path, 0, 0x00, 0, RUN_LEFT, [], [])
    )
    rules = Rules(offense_categories={"Run Left": OffenseCategoryRule(required=True)})
    violations = validate_gameplan(offense_gameplan([saved]), rules, make_pool([file]))
    assert [(v.rule_name, v.subject) for v in violations] == [
        (RuleName.UNUSABLE_PLAY, "FLIP"),
        (RuleName.CATEGORY_REQUIRED, "Run Left"),
    ]


# ── a play whose category changed ─────────────────────────────────────────────


def test_offense_changed_category_is_reported_and_counted_by_the_play_file() -> None:
    """Saved as Run Left; the file is now Run Middle. The play counts as Run
    Middle: Run Left is left with none, and Run Middle is over its cap of 0."""
    saved = make_off_record("OR45RL01", user_category=OFF_RUN_LEFT)
    file = OffensivePlay(
        "OR45RL01", PlayFile(saved.file_path, 0, 0x01, 0, OFF_RUN_MIDDLE, [], [])
    )
    rules = Rules(
        offense_categories={
            "Run Left": OffenseCategoryRule(required=True),
            "Run Middle": OffenseCategoryRule(max_count=0),
        }
    )
    assert validate_gameplan(offense_gameplan([saved]), rules, make_pool([file])) == (
        RuleViolation(
            RuleName.CATEGORY_CHANGED,
            "OR45RL01",
            "Run Left in the game plan, but Run Middle in the play file.",
        ),
        RuleViolation(
            RuleName.CATEGORY_REQUIRED, "Run Left", "Required, but has no plays."
        ),
        RuleViolation(
            RuleName.CATEGORY_MAX_COUNT, "Run Middle", "1 play; allows at most 0."
        ),
    )


def test_defense_changed_category_is_reported_and_counted_by_the_play_file() -> None:
    saved = make_record("NY31RL01", user_category=RUN_LEFT)
    file = DefensivePlay(
        "NY31RL01", PlayFile(saved.file_path, 0, 0x00, 0, DEF_RUN_MIDDLE, [], [])
    )
    rules = Rules(
        defense_categories={
            "Run Left": DefenseCategoryRule(required=True),
            "Run Middle": DefenseCategoryRule(max_count=0),
        }
    )
    assert validate_gameplan(defense_gameplan([saved]), rules, make_pool([file])) == (
        RuleViolation(
            RuleName.CATEGORY_CHANGED,
            "NY31RL01",
            "Run Left in the game plan, but Run Middle in the play file.",
        ),
        RuleViolation(
            RuleName.CATEGORY_REQUIRED, "Run Left", "Required, but has no plays."
        ),
        RuleViolation(
            RuleName.CATEGORY_MAX_COUNT, "Run Middle", "1 play; allows at most 0."
        ),
    )


def test_saved_bytes_that_name_the_same_category_are_not_a_change() -> None:
    """Bits 7-6 of the category byte vary within a category (pln.md 2.3): 0x85
    is Run Left, as 0x05 is."""
    saved = make_off_record("SAME", user_category=OFF_RUN_LEFT)
    file = OffensivePlay("SAME", PlayFile(saved.file_path, 0, 0x01, 0, 0x85, [], []))
    assert (
        validate_gameplan(offense_gameplan([saved]), Rules(), make_pool([file])) == ()
    )


# ── custom special plays ──────────────────────────────────────────────────────


def special_record(name: str, category: int, *, offense: bool) -> SpecialPlay:
    """A special play of `category` for one side, in the pool's Special folder."""
    side = 0x01 if offense else 0x00
    return SpecialPlay(name, play_file(name, side, side, special_category=category))


def with_special(offense: bool, category: int, record: Play) -> GamePlan:
    """A gameplan of one side whose custom special slot `category` holds
    `record`'s entry, saved as a special play of that category."""
    gp = offense_gameplan([]) if offense else defense_gameplan([])
    side = 0x01 if offense else 0x00
    gp.special_plays[category - 1].custom = CustomPlayRef(
        filename="\\".join(record.file_path.parts),
        play_category=side,
        special_category=category,
        user_category=side,
    )
    return gp


# Each side's game name for the first and the last custom special slot.
SLOT_NAMES = [
    (True, 1, "Field Goal/PAT"),
    (True, 10, "Squib Kick"),
    (False, 1, "Field Goal/PAT Defense"),
    (False, 10, "Squib Return"),
]
SLOT_IDS = ["offense first", "offense last", "defense first", "defense last"]


@pytest.mark.parametrize(("offense", "category", "name"), SLOT_NAMES, ids=SLOT_IDS)
def test_special_play_in_the_pool_is_clean(
    offense: bool, category: int, name: str
) -> None:
    record = special_record("KICK", category, offense=offense)
    gp = with_special(offense, category, record)
    assert validate_gameplan(gp, Rules(), make_pool([record])) == ()


@pytest.mark.parametrize(("offense", "category", "name"), SLOT_NAMES, ids=SLOT_IDS)
def test_special_play_that_does_not_exist(
    offense: bool, category: int, name: str
) -> None:
    """A custom special play is looked up like a normal one; its message
    names the slot by the side's game name."""
    record = special_record("KICK", category, offense=offense)
    gp = with_special(offense, category, record)
    assert validate_gameplan(gp, Rules(), make_pool([])) == (
        RuleViolation(
            RuleName.UNRESOLVED_PLAY,
            "KICK",
            f"In the {name} slot, but PNFL\\Special\\KICK.ply does not exist.",
        ),
    )


@pytest.mark.parametrize("offense", [True, False], ids=["offense", "defense"])
def test_special_play_file_that_cannot_be_read(offense: bool) -> None:
    record = special_record("KICK", 2, offense=offense)
    pool = make_pool([])
    pool.add_unreadable(record.file_path)
    name = "Kickoff" if offense else "Kick Return"
    assert validate_gameplan(with_special(offense, 2, record), Rules(), pool) == (
        RuleViolation(
            RuleName.UNRESOLVED_PLAY,
            "KICK",
            f"In the {name} slot, but PNFL\\Special\\KICK.ply cannot be read.",
        ),
    )


@pytest.mark.parametrize("offense", [True, False], ids=["offense", "defense"])
def test_normal_play_file_in_a_special_slot(offense: bool) -> None:
    """The file there is now a normal play of the gameplan's own side."""
    record = special_record("KICK", 2, offense=offense)
    side, run_left = (0x01, OFF_RUN_LEFT) if offense else (0x00, RUN_LEFT)
    play = PlayFile(record.file_path, 0, side, 0, run_left, [], [])
    file: OffensivePlay | DefensivePlay = (
        OffensivePlay("KICK", play) if offense else DefensivePlay("KICK", play)
    )
    name = "Kickoff" if offense else "Kick Return"
    gp = with_special(offense, 2, record)
    assert validate_gameplan(gp, Rules(), make_pool([file])) == (
        RuleViolation(
            RuleName.UNUSABLE_PLAY,
            "KICK",
            f"In the {name} slot, but it is not a special play.",
        ),
    )


@pytest.mark.parametrize(
    ("offense", "message"),
    [
        (True, "In the Kickoff slot, but it is a defensive play."),
        (False, "In the Kick Return slot, but it is an offensive play."),
    ],
    ids=["offense", "defense"],
)
def test_other_sides_special_play_file_in_a_special_slot(
    offense: bool, message: str
) -> None:
    saved = special_record("KICK", 2, offense=offense)
    file = special_record("KICK", 2, offense=not offense)
    gp = with_special(offense, 2, saved)
    assert validate_gameplan(gp, Rules(), make_pool([file])) == (
        RuleViolation(RuleName.UNUSABLE_PLAY, "KICK", message),
    )


@pytest.mark.parametrize(
    ("offense", "message"),
    [
        (True, "Field Goal/PAT in the game plan, but Punt in the play file."),
        (
            False,
            "Field Goal/PAT Defense in the game plan, "
            "but Punt Return in the play file.",
        ),
    ],
    ids=["offense", "defense"],
)
def test_special_play_whose_category_changed_leaves_its_slot_empty(
    offense: bool, message: str
) -> None:
    """The Field Goal/PAT slot's file is now a punt: reported, and a special
    slot takes only a play of its own category (pln.md section 3), so the
    required category has no custom play."""
    saved = special_record("KICK", 1, offense=offense)
    file = special_record("KICK", 3, offense=offense)  # the same path
    rules = Rules(required_special_categories=frozenset({1}))
    gp = with_special(offense, 1, saved)
    assert validate_gameplan(gp, rules, make_pool([file])) == (
        RuleViolation(RuleName.CATEGORY_CHANGED, "KICK", message),
        RuleViolation(
            RuleName.SPECIAL_CATEGORY_REQUIRED,
            "Field Goal/PAT" if offense else "Field Goal/PAT Defense",
            "Required, but has no custom play.",
        ),
    )


@pytest.mark.parametrize("offense", [True, False], ids=["offense", "defense"])
def test_special_play_that_cannot_be_used_leaves_its_slot_empty(offense: bool) -> None:
    """A required category whose custom play does not exist has no custom
    play: both lines show."""
    record = special_record("KICK", 2, offense=offense)
    rules = Rules(required_special_categories=frozenset({2}))
    gp = with_special(offense, 2, record)
    name = "Kickoff" if offense else "Kick Return"
    assert validate_gameplan(gp, rules, make_pool([])) == (
        RuleViolation(
            RuleName.UNRESOLVED_PLAY,
            "KICK",
            f"In the {name} slot, but PNFL\\Special\\KICK.ply does not exist.",
        ),
        RuleViolation(
            RuleName.SPECIAL_CATEGORY_REQUIRED,
            name,
            "Required, but has no custom play.",
        ),
    )


def test_special_play_that_cannot_be_used_leaves_the_stock_play() -> None:
    """With custom_special_play_required, a slot whose custom play does not
    exist is down to its stock play."""
    gp = special_gameplan(SpecialSlot(stock=STOCK_FG, custom=CUSTOM_FG))
    rules = Rules(custom_special_play_required=True)
    assert validate_gameplan(gp, rules, make_pool([])) == (
        RuleViolation(
            RuleName.UNRESOLVED_PLAY,
            "FGDEF",
            "In the Field Goal/PAT Defense slot, "
            "but PNFL\\Special\\FGDEF.ply does not exist.",
        ),
        RuleViolation(
            RuleName.CUSTOM_SPECIAL_PLAY_REQUIRED,
            "Field Goal/PAT Defense",
            "Uses a stock play; a custom play is required.",
        ),
    )


def test_play_problems_come_first_normal_slots_then_special_ones() -> None:
    """Each normal slot's problem in slot order, then each special slot's in
    category order, then the category rules."""
    ghost = make_record("GHOST", user_category=RUN_LEFT)
    gone = make_record("GONE", user_category=RUN_LEFT)
    gp = defense_gameplan_at({3: ghost, 1: gone})
    for category, name in ((9, "LATE"), (2, "EARLY")):
        record = special_record(name, category, offense=False)
        gp.special_plays[category - 1].custom = plan_entry(record)
    rules = Rules(defense_categories={"Run Left": DefenseCategoryRule(required=True)})
    violations = validate_gameplan(gp, rules, make_pool([]))
    assert [(v.rule_name, v.subject) for v in violations] == [
        (RuleName.UNRESOLVED_PLAY, "GONE"),
        (RuleName.UNRESOLVED_PLAY, "GHOST"),
        (RuleName.UNRESOLVED_PLAY, "EARLY"),
        (RuleName.UNRESOLVED_PLAY, "LATE"),
        (RuleName.CATEGORY_REQUIRED, "Run Left"),
    ]


def test_unresolved_play_is_not_counted_in_its_category() -> None:
    """GHOST is dropped from the counts, so Run Left holds one play, not two."""
    rl0 = make_record("RL0", user_category=RUN_LEFT)
    ghost = make_record("GHOST", user_category=RUN_LEFT)  # never added to the pool
    gp = defense_gameplan([rl0, ghost])
    rules = Rules(defense_categories={"Run Left": DefenseCategoryRule(max_count=1)})
    assert fired(gp, rules, make_pool([rl0])) == {RuleName.UNRESOLVED_PLAY}


def test_duplicate_play_names_both_slots_any_case() -> None:
    """Each repeat names its slot and the first one's; the first is not flagged.
    Slot 5 starts grid row 2 and slot 64 is the last."""
    rl0 = make_record("RL0", user_category=RUN_LEFT)
    gp = defense_gameplan_at(
        {
            0: rl0,
            4: make_record("rl0", user_category=RUN_LEFT),
            63: make_record("Rl0", user_category=RUN_LEFT),
        }
    )
    assert validate_gameplan(gp, Rules(), make_pool([rl0])) == (
        RuleViolation(
            RuleName.DUPLICATE_PLAY,
            "rl0",
            "Duplicate in slot 5 (2-1); already in slot 1 (1-1).",
        ),
        RuleViolation(
            RuleName.DUPLICATE_PLAY,
            "Rl0",
            "Duplicate in slot 64 (16-4); already in slot 1 (1-1).",
        ),
    )


def test_different_plays_are_not_duplicates() -> None:
    pool, gp = run_left(2)
    assert validate_gameplan(gp, Rules(), pool) == ()


# ── side ──────────────────────────────────────────────────────────────────────


def test_defense_gameplan_ignores_offense_rules() -> None:
    pool, gp = run_left(1)
    rules = Rules(
        offense_categories={"Run Left": OffenseCategoryRule(max_count=0)},
        allowed_offensive_categories=frozenset({"Run Middle"}),
    )
    assert validate_gameplan(gp, rules, pool) == ()


# ── offense harness ───────────────────────────────────────────────────────────


def make_off_record(
    name: str,
    *,
    user_category: int,
    qb_run: bool = False,
    rollout: bool = False,
    pass_logic: PassLogic | None = None,
) -> OffensivePlay:
    return OffensivePlay(
        name,
        play_file(name, 0x01, user_category),
        qb_run=qb_run,
        rollout=rollout,
        pass_logic=pass_logic,
    )


def offense_specials() -> list[SpecialSlot]:
    """Empty slots plus the stock clock plays every offense gameplan carries."""
    slots = empty_specials()
    for category in (11, 12):
        slots[category - 1] = SpecialSlot(
            stock=StockPlayRef(f"CLOCK{category}", 0, 0, 0x01, category, 0x00)
        )
    return slots


def offense_gameplan(records: Sequence[Play]) -> GamePlan:
    """An offense gameplan holding `records` in its first normal slots."""
    normal: list[PlayRef | None] = [plan_entry(r) for r in records]
    return GamePlan(
        profile_type=ProfileType.OFFENSE,
        normal_plays=normal + [None] * (GamePlan.NUMBER_NORMAL_PLAYS - len(normal)),
        special_plays=offense_specials(),
    )


def run_middle(count: int, *, qb_run: bool = False) -> tuple[PlayPool, GamePlan]:
    """`count` Run Middle plays, in the pool and in an offense gameplan."""
    records = [
        make_off_record(f"RM{i}", user_category=OFF_RUN_MIDDLE, qb_run=qb_run)
        for i in range(count)
    ]
    return make_pool(records), offense_gameplan(records)


def pass_medium_right(logics: Sequence[PassLogic]) -> tuple[PlayPool, GamePlan]:
    """One Pass Medium Right play per pass logic, in the pool and in an offense
    gameplan."""
    records = [
        make_off_record(
            f"PMR{i}", user_category=OFF_PASS_MEDIUM_RIGHT, pass_logic=logic
        )
        for i, logic in enumerate(logics)
    ]
    return make_pool(records), offense_gameplan(records)


# ── offense: count rules ──────────────────────────────────────────────────────


def test_offense_min_count_fires() -> None:
    """One below the minimum: 2 plays for a minimum of 3."""
    pool, gp = run_middle(2)
    rules = Rules(
        offense_categories={
            "Run Middle": OffenseCategoryRule(required=True, min_count=3)
        }
    )
    assert validate_gameplan(gp, rules, pool) == (
        RuleViolation(
            RuleName.CATEGORY_MIN_COUNT,
            "Run Middle",
            "2 plays; requires at least 3.",
        ),
    )


def test_offense_min_count_clean_at_limit() -> None:
    pool, gp = run_middle(3)
    rules = Rules(
        offense_categories={
            "Run Middle": OffenseCategoryRule(required=True, min_count=3)
        }
    )
    assert validate_gameplan(gp, rules, pool) == ()


def test_offense_required_fires() -> None:
    """A required offense category with no plays trips required."""
    gp = offense_gameplan([])
    rules = Rules(offense_categories={"Run Middle": OffenseCategoryRule(required=True)})
    assert validate_gameplan(gp, rules, make_pool([])) == (
        RuleViolation(
            RuleName.CATEGORY_REQUIRED,
            "Run Middle",
            "Required, but has no plays.",
        ),
    )


def test_offense_max_count_fires() -> None:
    """One past the cap: 3 plays over a cap of 2."""
    pool, gp = run_middle(3)
    rules = Rules(offense_categories={"Run Middle": OffenseCategoryRule(max_count=2)})
    assert validate_gameplan(gp, rules, pool) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_COUNT,
            "Run Middle",
            "3 plays; allows at most 2.",
        ),
    )


def test_offense_max_count_clean_at_limit() -> None:
    pool, gp = run_middle(2)
    rules = Rules(offense_categories={"Run Middle": OffenseCategoryRule(max_count=2)})
    assert validate_gameplan(gp, rules, pool) == ()


def test_offense_max_count_of_zero_fires() -> None:
    """The lowest cap: one play is one past it."""
    pool, gp = run_middle(1)
    rules = Rules(offense_categories={"Run Middle": OffenseCategoryRule(max_count=0)})
    assert validate_gameplan(gp, rules, pool) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_COUNT,
            "Run Middle",
            "1 play; allows at most 0.",
        ),
    )


def test_offense_not_allowed_fires() -> None:
    records = [make_off_record("RR0", user_category=OFF_RUN_RIGHT)]
    rules = Rules(allowed_offensive_categories=frozenset({"Run Middle"}))
    assert validate_gameplan(offense_gameplan(records), rules, make_pool(records)) == (
        RuleViolation(
            RuleName.CATEGORY_NOT_ALLOWED,
            "Run Right",
            "Not allowed; has 1 play.",
        ),
    )


def test_offense_gameplan_ignores_defense_rules() -> None:
    pool, gp = run_middle(1)
    rules = Rules(
        defense_categories={"Run Middle": DefenseCategoryRule(max_count=0)},
        allowed_defensive_categories=frozenset({"Run Left"}),
    )
    assert validate_gameplan(gp, rules, pool) == ()


# ── offense: attribute caps ───────────────────────────────────────────────────


def test_offense_max_qb_runs_count_fires() -> None:
    pool, gp = run_middle(2, qb_run=True)
    rules = Rules(
        offense_categories={"Run Middle": OffenseCategoryRule(max_qb_runs_count=1)}
    )
    assert validate_gameplan(gp, rules, pool) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_QB_RUNS,
            "Run Middle",
            "2 of 2 QB runs; allows at most 1.",
        ),
    )


def test_offense_max_qb_runs_count_clean() -> None:
    pool, gp = run_middle(1, qb_run=True)
    rules = Rules(
        offense_categories={"Run Middle": OffenseCategoryRule(max_qb_runs_count=1)}
    )
    assert RuleName.CATEGORY_MAX_QB_RUNS not in fired(gp, rules, pool)


def test_offense_max_rollouts_count_fires() -> None:
    records = [
        make_off_record(f"PSR{i}", user_category=OFF_PASS_SHORT_RIGHT, rollout=True)
        for i in range(2)
    ]
    rules = Rules(
        offense_categories={
            "Pass Short Right": OffenseCategoryRule(max_rollouts_count=1)
        }
    )
    assert validate_gameplan(offense_gameplan(records), rules, make_pool(records)) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_ROLLOUTS,
            "Pass Short Right",
            "2 of 2 rollouts; allows at most 1.",
        ),
    )


def test_offense_max_rollouts_count_clean() -> None:
    records = [
        make_off_record("PSR0", user_category=OFF_PASS_SHORT_RIGHT, rollout=True)
    ]
    rules = Rules(
        offense_categories={
            "Pass Short Right": OffenseCategoryRule(max_rollouts_count=1)
        }
    )
    gp = offense_gameplan(records)
    assert RuleName.CATEGORY_MAX_ROLLOUTS not in fired(gp, rules, make_pool(records))


def test_offense_max_timed_ratio_fires() -> None:
    pool, gp = pass_medium_right([PassLogic.TIMED, PassLogic.TIMED])
    rules = Rules(
        offense_categories={
            "Pass Medium Right": OffenseCategoryRule(max_timed_ratio=Fraction(1, 2))
        }
    )
    assert validate_gameplan(gp, rules, pool) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_TIMED,
            "Pass Medium Right",
            "2 of 2 timed passes; allows at most 1.",
        ),
    )


def test_offense_max_timed_ratio_clean() -> None:
    pool, gp = pass_medium_right([PassLogic.TIMED, PassLogic.CHECK_RECEIVERS])
    rules = Rules(
        offense_categories={
            "Pass Medium Right": OffenseCategoryRule(max_timed_ratio=Fraction(1, 2))
        }
    )
    assert RuleName.CATEGORY_MAX_TIMED not in fired(gp, rules, pool)


def test_offense_max_timed_percent_fires() -> None:
    """2 of 3 timed is 66.6%, over a 50% cap — compared exactly, no rounding."""
    pool, gp = pass_medium_right(
        [PassLogic.TIMED, PassLogic.TIMED, PassLogic.CHECK_RECEIVERS]
    )
    rules = Rules(
        offense_categories={
            "Pass Medium Right": OffenseCategoryRule(max_timed_percent=50)
        }
    )
    assert validate_gameplan(gp, rules, pool) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_TIMED,
            "Pass Medium Right",
            "2 of 3 timed passes; allows at most 1.",
        ),
    )


def test_offense_max_timed_percent_clean_at_cap() -> None:
    """1 of 2 timed is exactly 50%, the cap — allowed."""
    pool, gp = pass_medium_right([PassLogic.TIMED, PassLogic.CHECK_RECEIVERS])
    rules = Rules(
        offense_categories={
            "Pass Medium Right": OffenseCategoryRule(max_timed_percent=50)
        }
    )
    assert RuleName.CATEGORY_MAX_TIMED not in fired(gp, rules, pool)


def _timed(total: int, timed: int) -> tuple[PlayPool, GamePlan]:
    """`total` Pass Medium Right plays, the first `timed` of them timed."""
    return pass_medium_right(
        [PassLogic.TIMED] * timed + [PassLogic.CHECK_RECEIVERS] * (total - timed)
    )


def _timed_violations(
    total: int, timed: int, rule: OffenseCategoryRule
) -> tuple[RuleViolation, ...]:
    pool, gp = _timed(total, timed)
    rules = Rules(offense_categories={"Pass Medium Right": rule})
    return validate_gameplan(gp, rules, pool)


def test_ratio_cap_shows_allowed_plays() -> None:
    """A ratio cap reads as the plays it allows: 1/2 of 5 allows 2."""
    rule = OffenseCategoryRule(max_timed_ratio=Fraction(1, 2))
    assert _timed_violations(5, 3, rule) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_TIMED,
            "Pass Medium Right",
            "3 of 5 timed passes; allows at most 2.",
        ),
    )


def test_percent_cap_shows_allowed_plays() -> None:
    """A percent cap reads as the plays it allows: 50% of 5 allows 2."""
    rule = OffenseCategoryRule(max_timed_percent=50)
    assert _timed_violations(5, 3, rule) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_TIMED,
            "Pass Medium Right",
            "3 of 5 timed passes; allows at most 2.",
        ),
    )


def test_ratio_cap_at_limit_passes() -> None:
    """2 of 5 is the most a 1/2 cap allows."""
    rule = OffenseCategoryRule(max_timed_ratio=Fraction(1, 2))
    assert _timed_violations(5, 2, rule) == ()


def test_cap_allows_zero_plays() -> None:
    """A 1/2 cap on one play allows none."""
    rule = OffenseCategoryRule(max_timed_ratio=Fraction(1, 2))
    assert _timed_violations(1, 1, rule) == (
        RuleViolation(
            RuleName.CATEGORY_MAX_TIMED,
            "Pass Medium Right",
            "1 of 1 timed passes; allows at most 0.",
        ),
    )


# ── special categories ────────────────────────────────────────────────────────


def special_gameplan(slot: SpecialSlot, *, category: int = 1) -> GamePlan:
    """A defense gameplan whose special `category` holds `slot`."""
    slots = empty_specials()
    slots[category - 1] = slot
    return GamePlan(
        profile_type=ProfileType.DEFENSE,
        normal_plays=[None] * GamePlan.NUMBER_NORMAL_PLAYS,
        special_plays=slots,
    )


# A defense Field Goal/PAT Defense play in the pool, and its game plan entry.
FG_RECORD = SpecialPlay("FGDEF", play_file("FGDEF", 0x00, 0, special_category=1))
CUSTOM_FG = plan_entry(FG_RECORD)
STOCK_FG = StockPlayRef("STOCK1", 0, 0, 0x00, 1, 0x00)


@pytest.mark.parametrize(
    "offense,category,name",
    [(False, 2, "Kick Return"), (True, 3, "Punt")],
    ids=["defense", "offense"],
)
def test_special_category_required_fires(
    offense: bool, category: int, name: str
) -> None:
    """A required special category with no custom play; the message carries
    the side's game name for the slot, not its number."""
    gp = offense_gameplan([]) if offense else defense_gameplan([])
    rules = Rules(required_special_categories=frozenset({category}))
    assert validate_gameplan(gp, rules, make_pool([])) == (
        RuleViolation(
            RuleName.SPECIAL_CATEGORY_REQUIRED,
            name,
            "Required, but has no custom play.",
        ),
    )


@pytest.mark.parametrize(
    "category,name",
    [(1, "Field Goal/PAT Defense"), (10, "Squib Return")],
    ids=["first", "last"],
)
def test_special_category_required_stock_only_fires(category: int, name: str) -> None:
    """The stock play doesn't count, in the first and the last category that
    has a custom slot."""
    stock = StockPlayRef(f"STOCK{category}", 0, 0, 0x00, category, 0x00)
    gp = special_gameplan(SpecialSlot(stock=stock), category=category)
    rules = Rules(required_special_categories=frozenset({category}))
    assert validate_gameplan(gp, rules, make_pool([])) == (
        RuleViolation(
            RuleName.SPECIAL_CATEGORY_REQUIRED,
            name,
            "Required, but has no custom play.",
        ),
    )


@pytest.mark.parametrize(
    "slot",
    [SpecialSlot(custom=CUSTOM_FG), SpecialSlot(stock=STOCK_FG, custom=CUSTOM_FG)],
    ids=["custom", "stock and custom"],
)
def test_special_category_required_met_by_custom_play(slot: SpecialSlot) -> None:
    rules = Rules(required_special_categories=frozenset({1}))
    pool = make_pool([FG_RECORD])
    assert validate_gameplan(special_gameplan(slot), rules, pool) == ()


@pytest.mark.parametrize(
    "category,name",
    [(1, "Field Goal/PAT Defense"), (10, "Squib Return")],
    ids=["first", "last"],
)
def test_custom_special_play_required_fires(category: int, name: str) -> None:
    """With custom_special_play_required, a stock-only special slot is flagged,
    in the first and the last category that has a custom slot."""
    stock = StockPlayRef(f"STOCK{category}", 0, 0, 0x00, category, 0x00)
    gp = special_gameplan(SpecialSlot(stock=stock), category=category)
    rules = Rules(custom_special_play_required=True)
    assert validate_gameplan(gp, rules, make_pool([])) == (
        RuleViolation(
            RuleName.CUSTOM_SPECIAL_PLAY_REQUIRED,
            name,
            "Uses a stock play; a custom play is required.",
        ),
    )


@pytest.mark.parametrize(
    "slot",
    [
        SpecialSlot(custom=CUSTOM_FG),
        SpecialSlot(stock=STOCK_FG, custom=CUSTOM_FG),
        SpecialSlot(),
    ],
    ids=["custom", "stock and custom", "empty"],
)
def test_custom_special_play_required_clean(slot: SpecialSlot) -> None:
    """Only a stock play with no custom one trips the rule; an empty slot is
    the required-special rule's concern."""
    rules = Rules(custom_special_play_required=True)
    pool = make_pool([FG_RECORD])
    assert validate_gameplan(special_gameplan(slot), rules, pool) == ()


def test_custom_special_play_not_required_by_default() -> None:
    gp = special_gameplan(SpecialSlot(stock=STOCK_FG))
    assert validate_gameplan(gp, Rules(), make_pool([])) == ()


def test_custom_special_play_required_ignores_clock_categories() -> None:
    """Clock categories are stock-only, so their stock plays never trip the rule."""
    gp = offense_gameplan([])
    rules = Rules(custom_special_play_required=True)
    assert validate_gameplan(gp, rules, make_pool([])) == ()


def test_required_stock_only_special_reported_once_with_both_rules() -> None:
    """A required category with only its stock play breaks both special rules;
    it gets one line, the required one."""
    gp = special_gameplan(SpecialSlot(stock=STOCK_FG))
    rules = Rules(
        required_special_categories=frozenset({1}), custom_special_play_required=True
    )
    assert validate_gameplan(gp, rules, make_pool([])) == (
        RuleViolation(
            RuleName.SPECIAL_CATEGORY_REQUIRED,
            "Field Goal/PAT Defense",
            "Required, but has no custom play.",
        ),
    )
