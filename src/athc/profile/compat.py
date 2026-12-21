"""Check a coaching profile's play categories against a gameplan's custom plays.

A profile weights play categories per situation (and PAT); the gameplan must back
every used category with at least one *custom* play. Normal run/pass categories
map to the 64 normal slots; special categories (FG/PAT, punt, the fakes)
map to the 10 custom special slots. Clock and "random" meta-categories aren't
backed by individual custom plays and are skipped.

Profile and gameplan must be the same side (offense/defense) — the caller checks
that first. Rules are not consulted here; this only compares categories to plays.

`check_gameplan_compatibility` reports profile categories the gameplan does not
back, as `CompatIssue`s, each with its subject (the category's name) and message
apart.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from athc.fbpro98_gameplan import GamePlan, PlayRef
from athc.fbpro98_play import resolve_category
from athc.fbpro98_profile import Profile
from athc.profile.display import category_name
from athc.profile.rules import (
    FAKE_FIELD_GOAL_PASS,
    FAKE_FIELD_GOAL_RUN,
    FAKE_PUNT_PASS,
    FAKE_PUNT_RUN,
    FIELD_GOAL_PAT,
    GOAL_LINE_PASS,
    GOAL_LINE_RUN,
    PASS_LONG_ANY,
    PASS_LONG_LEFT,
    PASS_LONG_MIDDLE,
    PASS_LONG_RIGHT,
    PASS_MEDIUM_ANY,
    PASS_MEDIUM_LEFT,
    PASS_MEDIUM_MIDDLE,
    PASS_MEDIUM_RIGHT,
    PASS_SHORT_ANY,
    PASS_SHORT_LEFT,
    PASS_SHORT_MIDDLE,
    PASS_SHORT_RIGHT,
    PUNT,
    RAZZLE_DAZZLE_PASS,
    RAZZLE_DAZZLE_RUN,
    RUN_LEFT,
    RUN_MIDDLE,
    RUN_RIGHT,
)

# The 16 normal (non-special, non-clock) play categories a profile can use.
_NORMAL_CATEGORIES: frozenset[int] = frozenset(range(0x00, 0x10))

# Gameplan offense category name -> the profile category it covers. Names match
# the OffensiveCategory enum's long names; offense keeps pass directions.
_OFFENSE_NORMAL_CATEGORIES: dict[str, frozenset[int]] = {
    "Goal Line Run": frozenset({GOAL_LINE_RUN}),
    "Razzle Dazzle Run": frozenset({RAZZLE_DAZZLE_RUN}),
    "Run Left": frozenset({RUN_LEFT}),
    "Run Middle": frozenset({RUN_MIDDLE}),
    "Run Right": frozenset({RUN_RIGHT}),
    "Goal Line Pass": frozenset({GOAL_LINE_PASS}),
    "Razzle Dazzle Pass": frozenset({RAZZLE_DAZZLE_PASS}),
    "Pass Long Left": frozenset({PASS_LONG_LEFT}),
    "Pass Long Middle": frozenset({PASS_LONG_MIDDLE}),
    "Pass Long Right": frozenset({PASS_LONG_RIGHT}),
    "Pass Medium Left": frozenset({PASS_MEDIUM_LEFT}),
    "Pass Medium Middle": frozenset({PASS_MEDIUM_MIDDLE}),
    "Pass Medium Right": frozenset({PASS_MEDIUM_RIGHT}),
    "Pass Short Left": frozenset({PASS_SHORT_LEFT}),
    "Pass Short Middle": frozenset({PASS_SHORT_MIDDLE}),
    "Pass Short Right": frozenset({PASS_SHORT_RIGHT}),
}

# Gameplan defense category name -> profile categories covered. Names match the
# DefensiveCategory enum's long names; defense collapses pass directions, so
# one play covers all three (e.g. "Pass Long" -> long left/middle/right).
_DEFENSE_NORMAL_CATEGORIES: dict[str, frozenset[int]] = {
    "Goal Line Run": frozenset({GOAL_LINE_RUN}),
    "Razzle Dazzle Run": frozenset({RAZZLE_DAZZLE_RUN}),
    "Run Left": frozenset({RUN_LEFT}),
    "Run Middle": frozenset({RUN_MIDDLE}),
    "Run Right": frozenset({RUN_RIGHT}),
    "Goal Line Pass": frozenset({GOAL_LINE_PASS}),
    "Razzle Dazzle Pass": frozenset({RAZZLE_DAZZLE_PASS}),
    "Pass Long": PASS_LONG_ANY,
    "Pass Medium": PASS_MEDIUM_ANY,
    "Pass Short": PASS_SHORT_ANY,
}

# Profile special category -> gameplan custom special slot (1-10). Slot numbers
# are side-independent (FG/PAT = 1 on offense and defense, etc.).
_SPECIAL_SLOT_BY_CATEGORY: dict[int, int] = {
    FIELD_GOAL_PAT: 1,
    PUNT: 3,
    FAKE_FIELD_GOAL_RUN: 5,
    FAKE_FIELD_GOAL_PASS: 6,
    FAKE_PUNT_RUN: 7,
    FAKE_PUNT_PASS: 8,
}

_MISSING = "No custom play in the game plan."


class CompatKind(StrEnum):
    """Identifier for each kind of profile/gameplan incompatibility."""

    MISSING_NORMAL_CATEGORY = "missing_normal_category"
    MISSING_SPECIAL_CATEGORY = "missing_special_category"


@dataclass(frozen=True, slots=True)
class CompatIssue:
    """One profile/gameplan incompatibility: the category's name (`subject`) and
    the message, apart. `category` is the .prf category byte at fault."""

    kind: CompatKind
    category: int
    subject: str
    message: str


def check_gameplan_compatibility(
    profile: Profile, gameplan: GamePlan
) -> tuple[CompatIssue, ...]:
    """Report categories the profile uses that the gameplan has no custom play for.

    Profile and gameplan must already be the same side. Normal categories are
    checked against the 64 normal slots, special categories against the 10
    custom special slots; clock/random categories are ignored. A missing normal
    category is reported once per name, by its first category: defense names one
    pass group for its three directions.
    """
    used = _used_categories(profile)
    issues: list[CompatIssue] = []

    name_categories = (
        _OFFENSE_NORMAL_CATEGORIES if profile.is_offense else _DEFENSE_NORMAL_CATEGORIES
    )
    present = _present_normal_categories(gameplan, name_categories)
    reported: set[str] = set()
    for category in sorted((used & _NORMAL_CATEGORIES) - present):
        name = category_name(category, profile.profile_type)
        if name in reported:
            continue
        reported.add(name)
        issues.append(
            CompatIssue(CompatKind.MISSING_NORMAL_CATEGORY, category, name, _MISSING)
        )

    for category in sorted(used & _SPECIAL_SLOT_BY_CATEGORY.keys()):
        slot = _SPECIAL_SLOT_BY_CATEGORY[category]
        if gameplan.custom_special_plays[slot - 1] is None:
            issues.append(
                CompatIssue(
                    CompatKind.MISSING_SPECIAL_CATEGORY,
                    category,
                    category_name(category, profile.profile_type),
                    _MISSING,
                )
            )

    return tuple(issues)


def _used_categories(profile: Profile) -> frozenset[int]:
    """Distinct play categories weighted > 0 across situations and PATs."""
    categories: set[int] = set()
    for situation in profile.situations:
        categories |= situation.category_weights.categories_with_weight()
    for pat in profile.pat_situations:
        categories |= pat.category_weights.categories_with_weight()
    return frozenset(categories)


def _present_normal_categories(
    gameplan: GamePlan, name_categories: dict[str, frozenset[int]]
) -> frozenset[int]:
    """Profile categories covered by the gameplan's custom normal plays."""
    categories: set[int] = set()
    for play in gameplan.normal_plays:
        if play is None:
            continue
        categories |= name_categories.get(_category_name(play), frozenset())
    return frozenset(categories)


def _category_name(play: PlayRef) -> str:
    """Game category name for a custom play, from its category bytes."""
    return resolve_category(
        play.play_category, play.special_category, play.user_category
    ).long


__all__ = [
    "CompatIssue",
    "CompatKind",
    "check_gameplan_compatibility",
]
