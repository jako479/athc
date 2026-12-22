"""Unit tests for the profile categories and the sets each side can call.

The expected IDs and sets are written out from docs/formats/prf.md section
2.3.2, not taken from the library.
"""

from __future__ import annotations

import pytest

from athc.fbpro98_profile import (
    DEFENSE_CATEGORIES,
    DEFENSE_PAT_CATEGORIES,
    OFFENSE_CATEGORIES,
    OFFENSE_PAT_CATEGORIES,
    CategoryWeights,
    PatSituation,
    Profile,
    ProfileCategory,
    ProfileType,
    Situation,
    SubstitutionSettings,
)

IDS = {
    "GOAL_LINE_RUN": 0x00,
    "RAZZLE_DAZZLE_RUN": 0x01,
    "RUN_LEFT": 0x02,
    "RUN_MIDDLE": 0x03,
    "RUN_RIGHT": 0x04,
    "GOAL_LINE_PASS": 0x05,
    "RAZZLE_DAZZLE_PASS": 0x06,
    "PASS_LONG_LEFT": 0x07,
    "PASS_LONG_MIDDLE": 0x08,
    "PASS_LONG_RIGHT": 0x09,
    "PASS_MEDIUM_LEFT": 0x0A,
    "PASS_MEDIUM_MIDDLE": 0x0B,
    "PASS_MEDIUM_RIGHT": 0x0C,
    "PASS_SHORT_LEFT": 0x0D,
    "PASS_SHORT_MIDDLE": 0x0E,
    "PASS_SHORT_RIGHT": 0x0F,
    "FIELD_GOAL_PAT": 0x10,
    "FAKE_FIELD_GOAL_RUN": 0x11,
    "FAKE_FIELD_GOAL_PASS": 0x12,
    "PUNT": 0x13,
    "FAKE_PUNT_RUN": 0x14,
    "FAKE_PUNT_PASS": 0x15,
    "RUN_CLOCK": 0x16,
    "RUN_RANDOM": 0x17,
    "PASS_LONG_RANDOM": 0x18,
    "PASS_MEDIUM_RANDOM": 0x19,
    "PASS_SHORT_RANDOM": 0x1A,
}

# Offense: every category. Defense: one category per pass depth (its Left
# one), no Run Clock and no random category. A PAT: neither Punt, a fake punt
# nor Run Clock.
OFFENSE = frozenset(range(0x00, 0x1B))
DEFENSE = frozenset({*range(0x00, 0x08), 0x0A, 0x0D, *range(0x10, 0x16)})
NOT_FOR_A_PAT = frozenset({0x13, 0x14, 0x15, 0x16})


def test_every_category_has_its_id() -> None:
    assert {member.name: member.value for member in ProfileCategory} == IDS


def test_a_category_is_its_id() -> None:
    """A member compares and hashes as the ID a profile stores."""
    assert ProfileCategory.PUNT == 0x13
    assert ProfileCategory(0x13) is ProfileCategory.PUNT
    assert 0x13 in frozenset({ProfileCategory.PUNT})


@pytest.mark.parametrize("category_id", [-1, 0x1B])
def test_one_past_the_ids_is_no_category(category_id: int) -> None:
    with pytest.raises(ValueError):
        ProfileCategory(category_id)


def test_what_each_side_can_call() -> None:
    assert OFFENSE_CATEGORIES == OFFENSE
    assert DEFENSE_CATEGORIES == DEFENSE
    assert OFFENSE_PAT_CATEGORIES == OFFENSE - NOT_FOR_A_PAT
    assert DEFENSE_PAT_CATEGORIES == DEFENSE - NOT_FOR_A_PAT


def test_what_defense_cannot_call() -> None:
    """The Middle and Right pass of each depth, Run Clock and the randoms."""
    assert OFFENSE_CATEGORIES - DEFENSE_CATEGORIES == frozenset(
        {0x08, 0x09, 0x0B, 0x0C, 0x0E, 0x0F, 0x16, 0x17, 0x18, 0x19, 0x1A}
    )


@pytest.mark.parametrize(
    ("profile_type", "valid"),
    [(ProfileType.OFFENSE, OFFENSE), (ProfileType.DEFENSE, DEFENSE)],
)
def test_a_profile_knows_what_its_side_can_call(
    profile_type: ProfileType, valid: frozenset[int]
) -> None:
    weights = CategoryWeights(0x10, 10, 0x11, 0, 0x12, 0)
    profile = Profile(
        profile_type=profile_type,
        substitutions=SubstitutionSettings.default(),
        situations=[Situation(stop_clock=False, category_weights=weights)],
        pat_situations=[PatSituation(category_weights=weights)],
        field_goal_range=20,
        use_audibles=False,
    )
    assert profile.valid_categories == valid
    assert profile.valid_pat_categories == valid - NOT_FOR_A_PAT
