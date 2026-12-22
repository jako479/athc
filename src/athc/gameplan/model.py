"""Rule violations reported by the gameplan validators."""

from __future__ import annotations

from enum import StrEnum
from typing import NamedTuple


class RuleName(StrEnum):
    """Identifier for each kind of rule violation. Values are stable strings."""

    DUPLICATE_PLAY = "duplicate_play"
    UNRESOLVED_PLAY = "unresolved_play"
    UNUSABLE_PLAY = "unusable_play"
    CATEGORY_CHANGED = "category_changed"
    CATEGORY_REQUIRED = "category_required"
    CATEGORY_NOT_ALLOWED = "category_not_allowed"
    CATEGORY_MIN_COUNT = "category_min_count"
    CATEGORY_MAX_COUNT = "category_max_count"
    CATEGORY_MAX_QB_RUNS = "category_max_qb_runs"
    CATEGORY_MAX_ROLLOUTS = "category_max_rollouts"
    CATEGORY_MAX_TIMED = "category_max_timed"
    CATEGORY_MAX_TWO_DL = "category_max_two_dl"
    SPECIAL_CATEGORY_REQUIRED = "special_category_required"
    CUSTOM_SPECIAL_PLAY_REQUIRED = "custom_special_play_required"


class RuleViolation(NamedTuple):
    """One rule violation: what it is about (a category such as "Run Middle",
    or a play's name) and the message, apart."""

    rule_name: RuleName
    subject: str
    message: str
