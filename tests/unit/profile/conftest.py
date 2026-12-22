"""Shared paths and profile builders for profile tool-logic unit tests."""

from __future__ import annotations

import copy
from pathlib import Path

from athc.fbpro98_profile import (
    CategoryWeights,
    PatSituation,
    Profile,
    ProfileCategory,
    ProfileType,
    Situation,
    SubstitutionSettings,
)
from athc.profile.rules import PercentBound, SubstitutionRule

DATA = Path(__file__).resolve().parent / "data"

# The profile categories by their bare names, so a test's weights stay short.
GOAL_LINE_RUN = ProfileCategory.GOAL_LINE_RUN
RAZZLE_DAZZLE_RUN = ProfileCategory.RAZZLE_DAZZLE_RUN
RUN_LEFT = ProfileCategory.RUN_LEFT
RUN_MIDDLE = ProfileCategory.RUN_MIDDLE
RUN_RIGHT = ProfileCategory.RUN_RIGHT
GOAL_LINE_PASS = ProfileCategory.GOAL_LINE_PASS
RAZZLE_DAZZLE_PASS = ProfileCategory.RAZZLE_DAZZLE_PASS
PASS_LONG_LEFT = ProfileCategory.PASS_LONG_LEFT
PASS_LONG_MIDDLE = ProfileCategory.PASS_LONG_MIDDLE
PASS_LONG_RIGHT = ProfileCategory.PASS_LONG_RIGHT
PASS_MEDIUM_LEFT = ProfileCategory.PASS_MEDIUM_LEFT
PASS_MEDIUM_MIDDLE = ProfileCategory.PASS_MEDIUM_MIDDLE
PASS_MEDIUM_RIGHT = ProfileCategory.PASS_MEDIUM_RIGHT
PASS_SHORT_LEFT = ProfileCategory.PASS_SHORT_LEFT
PASS_SHORT_MIDDLE = ProfileCategory.PASS_SHORT_MIDDLE
PASS_SHORT_RIGHT = ProfileCategory.PASS_SHORT_RIGHT
FIELD_GOAL_PAT = ProfileCategory.FIELD_GOAL_PAT
FAKE_FIELD_GOAL_RUN = ProfileCategory.FAKE_FIELD_GOAL_RUN
FAKE_FIELD_GOAL_PASS = ProfileCategory.FAKE_FIELD_GOAL_PASS
PUNT = ProfileCategory.PUNT
FAKE_PUNT_RUN = ProfileCategory.FAKE_PUNT_RUN
FAKE_PUNT_PASS = ProfileCategory.FAKE_PUNT_PASS
RUN_CLOCK = ProfileCategory.RUN_CLOCK
RUN_RANDOM = ProfileCategory.RUN_RANDOM
PASS_LONG_RANDOM = ProfileCategory.PASS_LONG_RANDOM
PASS_MEDIUM_RANDOM = ProfileCategory.PASS_MEDIUM_RANDOM
PASS_SHORT_RANDOM = ProfileCategory.PASS_SHORT_RANDOM

# Each game category -> the .prf category it stands for. Offense keeps the pass
# directions; a defensive pass has none, so each depth is its Left category.
OFFENSE_CATEGORIES_BY_NAME: dict[str, frozenset[int]] = {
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
DEFENSE_CATEGORIES_BY_NAME: dict[str, frozenset[int]] = {
    "Goal Line Run": frozenset({GOAL_LINE_RUN}),
    "Razzle Dazzle Run": frozenset({RAZZLE_DAZZLE_RUN}),
    "Run Left": frozenset({RUN_LEFT}),
    "Run Middle": frozenset({RUN_MIDDLE}),
    "Run Right": frozenset({RUN_RIGHT}),
    "Goal Line Pass": frozenset({GOAL_LINE_PASS}),
    "Razzle Dazzle Pass": frozenset({RAZZLE_DAZZLE_PASS}),
    "Pass Long": frozenset({PASS_LONG_LEFT}),
    "Pass Medium": frozenset({PASS_MEDIUM_LEFT}),
    "Pass Short": frozenset({PASS_SHORT_LEFT}),
}


def weights(c1: int, w1: int, c2: int, w2: int, c3: int, w3: int) -> CategoryWeights:
    return CategoryWeights(c1, w1, c2, w2, c3, w3)


def exact_substitution(out: int, in_: int) -> SubstitutionRule:
    """A substitution rule pinning both sides to exact values."""
    return SubstitutionRule(
        out_percent=PercentBound(exact=out), in_percent=PercentBound(exact=in_)
    )


# Every situation/PAT shares one baseline so a diff isolates the change a test makes.
_BASE = weights(RUN_MIDDLE, 4, PASS_SHORT_LEFT, 3, PASS_MEDIUM_LEFT, 3)
_PAT_BASE = weights(FIELD_GOAL_PAT, 10, FAKE_FIELD_GOAL_RUN, 0, FAKE_FIELD_GOAL_PASS, 0)


def make_profile(
    profile_type: ProfileType = ProfileType.OFFENSE,
    *,
    field_goal_range: int = 20,
    use_audibles: bool = False,
    substitutions: SubstitutionSettings | None = None,
    category_weights: CategoryWeights | None = None,
) -> Profile:
    """A valid baseline profile: every situation uses the same weights (RM 4,
    PSL 3, PML 3), every PAT the same kick.

    `category_weights` overrides the per-situation weights (e.g. a single-category
    profile for minimum-count tests).
    """
    base = category_weights or _BASE
    # Each record gets its own weights, so an edit to one leaves the rest.
    return Profile(
        profile_type=profile_type,
        substitutions=substitutions or SubstitutionSettings.default(),
        situations=[
            Situation(stop_clock=False, category_weights=copy.copy(base))
            for _ in range(Profile.NUMBER_SITUATIONS)
        ],
        pat_situations=[
            PatSituation(category_weights=copy.copy(_PAT_BASE))
            for _ in range(Profile.NUMBER_PAT_SITUATIONS)
        ],
        field_goal_range=field_goal_range,
        use_audibles=use_audibles,
    )


def edited[T](model: T, **changes: object) -> T:
    """A deep copy of `model` with `changes` assigned to its fields."""
    out = copy.deepcopy(model)
    for name, value in changes.items():
        setattr(out, name, value)
    return out


def replace_situation(
    profile: Profile, situation_number: int, **changes: object
) -> Profile:
    """A deep copy of `profile` with `changes` assigned to situation
    `situation_number`."""
    out = copy.deepcopy(profile)
    situation = out.situations[situation_number - 1]
    for name, value in changes.items():
        setattr(situation, name, value)
    return out
