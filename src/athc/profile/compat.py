"""Check a coaching profile's play categories against a gameplan's custom plays.

A profile weights play categories per situation (and PAT); the gameplan must back
every used category with at least one *custom* play. Normal run/pass categories
map to the 64 normal slots; special categories (FG/PAT, punt, the fakes)
map to the 10 custom special slots. Run Clock and the random categories aren't
backed by one custom play and are skipped, and so is a category the profile's
side cannot use: the profile's own check reports it, and no play could back it.

Profile and gameplan must be the same side (offense/defense) — the caller checks
that first. Rules are not consulted here; this only compares categories to plays.
A play's category is the one its gameplan entry holds, so a caller that wants the
play files' categories passes the gameplan as the game loads it
(`athc.gameplan.loaded_gameplan`).

`check_gameplan_compatibility` reports profile categories the gameplan does not
back, as `CompatIssue`s, each with its subject (the category's name) and message
apart.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from athc.fbpro98_gameplan import GamePlan, PlayRef
from athc.fbpro98_play import (
    DefensiveCategory,
    OffensiveCategory,
    PlayCategory,
    resolve_category,
)
from athc.fbpro98_profile import Profile, ProfileCategory
from athc.profile.display import category_name

_C = ProfileCategory

# Play category -> the profile category it backs: what a normal play in the
# gameplan lets the profile call. Offense keeps the pass directions; a
# defensive pass has none, so each depth backs its one category. A User
# Specific play backs none.
_OFFENSE_NORMAL_CATEGORIES: Mapping[PlayCategory, ProfileCategory] = {
    OffensiveCategory.GOAL_LINE_RUN: _C.GOAL_LINE_RUN,
    OffensiveCategory.RAZZLE_DAZZLE_RUN: _C.RAZZLE_DAZZLE_RUN,
    OffensiveCategory.RUN_LEFT: _C.RUN_LEFT,
    OffensiveCategory.RUN_MIDDLE: _C.RUN_MIDDLE,
    OffensiveCategory.RUN_RIGHT: _C.RUN_RIGHT,
    OffensiveCategory.GOAL_LINE_PASS: _C.GOAL_LINE_PASS,
    OffensiveCategory.RAZZLE_DAZZLE_PASS: _C.RAZZLE_DAZZLE_PASS,
    OffensiveCategory.PASS_LONG_LEFT: _C.PASS_LONG_LEFT,
    OffensiveCategory.PASS_LONG_MIDDLE: _C.PASS_LONG_MIDDLE,
    OffensiveCategory.PASS_LONG_RIGHT: _C.PASS_LONG_RIGHT,
    OffensiveCategory.PASS_MEDIUM_LEFT: _C.PASS_MEDIUM_LEFT,
    OffensiveCategory.PASS_MEDIUM_MIDDLE: _C.PASS_MEDIUM_MIDDLE,
    OffensiveCategory.PASS_MEDIUM_RIGHT: _C.PASS_MEDIUM_RIGHT,
    OffensiveCategory.PASS_SHORT_LEFT: _C.PASS_SHORT_LEFT,
    OffensiveCategory.PASS_SHORT_MIDDLE: _C.PASS_SHORT_MIDDLE,
    OffensiveCategory.PASS_SHORT_RIGHT: _C.PASS_SHORT_RIGHT,
}
_DEFENSE_NORMAL_CATEGORIES: Mapping[PlayCategory, ProfileCategory] = {
    DefensiveCategory.GOAL_LINE_RUN: _C.GOAL_LINE_RUN,
    DefensiveCategory.RAZZLE_DAZZLE_RUN: _C.RAZZLE_DAZZLE_RUN,
    DefensiveCategory.RUN_LEFT: _C.RUN_LEFT,
    DefensiveCategory.RUN_MIDDLE: _C.RUN_MIDDLE,
    DefensiveCategory.RUN_RIGHT: _C.RUN_RIGHT,
    DefensiveCategory.GOAL_LINE_PASS: _C.GOAL_LINE_PASS,
    DefensiveCategory.RAZZLE_DAZZLE_PASS: _C.RAZZLE_DAZZLE_PASS,
    DefensiveCategory.PASS_LONG: _C.PASS_LONG_LEFT,
    DefensiveCategory.PASS_MEDIUM: _C.PASS_MEDIUM_LEFT,
    DefensiveCategory.PASS_SHORT: _C.PASS_SHORT_LEFT,
}

# Profile special category -> gameplan custom special slot (1-10). Slot numbers
# are side-independent (FG/PAT = 1 on offense and defense, etc.).
_SPECIAL_SLOT_BY_CATEGORY: Mapping[ProfileCategory, int] = {
    _C.FIELD_GOAL_PAT: 1,
    _C.PUNT: 3,
    _C.FAKE_FIELD_GOAL_RUN: 5,
    _C.FAKE_FIELD_GOAL_PASS: 6,
    _C.FAKE_PUNT_RUN: 7,
    _C.FAKE_PUNT_PASS: 8,
}

_MISSING = "No custom play in the game plan."


class CompatKind(StrEnum):
    """Identifier for each kind of profile/gameplan incompatibility."""

    MISSING_NORMAL_CATEGORY = "missing_normal_category"
    MISSING_SPECIAL_CATEGORY = "missing_special_category"


@dataclass(frozen=True, slots=True)
class CompatIssue:
    """One profile/gameplan incompatibility: the category's name (`subject`) and
    the message, apart. `category` is the profile category at fault."""

    kind: CompatKind
    category: ProfileCategory
    subject: str
    message: str


def check_gameplan_compatibility(
    profile: Profile, gameplan: GamePlan
) -> tuple[CompatIssue, ...]:
    """Report categories the profile uses that the gameplan has no custom play for.

    Profile and gameplan must already be the same side. Normal categories are
    checked against the 64 normal slots, special categories against the 10
    custom special slots; Run Clock, the random categories and the categories
    the side cannot use are ignored. Issues come in category order, normal
    ones first.
    """
    used = _used_categories(profile)
    backing = (
        _OFFENSE_NORMAL_CATEGORIES if profile.is_offense else _DEFENSE_NORMAL_CATEGORIES
    )
    present = _present_normal_categories(gameplan, backing)
    issues = [
        CompatIssue(
            CompatKind.MISSING_NORMAL_CATEGORY,
            category,
            category_name(category, profile.profile_type),
            _MISSING,
        )
        for category in sorted(used & frozenset(backing.values()) - present)
    ]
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


def _used_categories(profile: Profile) -> frozenset[ProfileCategory]:
    """The categories weighted above 0 where the profile can call them: in a
    situation, the side's categories; in a PAT, the fewer a PAT can use."""
    in_situations: set[int] = set()
    for situation in profile.situations:
        in_situations |= situation.category_weights.categories_with_weight()
    in_pats: set[int] = set()
    for pat in profile.pat_situations:
        in_pats |= pat.category_weights.categories_with_weight()
    return frozenset(
        category
        for category in profile.valid_categories
        if category in in_situations
        or (category in in_pats and category in profile.valid_pat_categories)
    )


def _present_normal_categories(
    gameplan: GamePlan, backing: Mapping[PlayCategory, ProfileCategory]
) -> frozenset[ProfileCategory]:
    """Profile categories covered by the gameplan's normal plays."""
    categories = (
        backing.get(_category(play))
        for play in gameplan.normal_plays
        if play is not None
    )
    return frozenset(category for category in categories if category is not None)


def _category(play: PlayRef) -> PlayCategory:
    """A gameplan play's category, from its category bytes."""
    return resolve_category(
        play.play_category, play.special_category, play.user_category
    )


__all__ = [
    "CompatIssue",
    "CompatKind",
    "check_gameplan_compatibility",
]
