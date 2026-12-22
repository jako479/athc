"""Rule violations reported by `validate_profile`."""

from __future__ import annotations

from enum import StrEnum
from typing import NamedTuple


class RuleName(StrEnum):
    """Identifier for each kind of rule violation. Values are stable strings."""

    AUDIBLES_UNCHECKED = "audibles_unchecked"
    SUBSTITUTION = "substitution"
    OFFENSE_INVALID_CATEGORY = "offense_invalid_category"
    OFFENSE_ALLOWED_CATEGORIES = "offense_allowed_categories"
    OFFENSE_DISALLOWED_CATEGORY = "offense_disallowed_category"
    OFFENSE_MANDATORY_CATEGORY = "offense_mandatory_category"
    OFFENSE_MIN_CATEGORIES = "offense_min_categories"
    OFFENSE_NO_CATEGORY = "offense_no_category"
    DEFENSE_INVALID_CATEGORY = "defense_invalid_category"
    DEFENSE_ALLOWED_CATEGORIES = "defense_allowed_categories"
    DEFENSE_DISALLOWED_CATEGORY = "defense_disallowed_category"
    DEFENSE_MANDATORY_CATEGORY = "defense_mandatory_category"
    DEFENSE_MIN_CATEGORIES = "defense_min_categories"
    DEFENSE_NO_CATEGORY = "defense_no_category"


class RuleViolation(NamedTuple):
    """One rule violation: what it is about (`Audibles`, `Situation 246`,
    `PAT situation 12`) and the message, apart. `situation_number` (1..2520)
    is set for a regular situation's violations; profile-wide ones (audibles,
    substitution) and a PAT situation's leave it None."""

    rule_name: RuleName
    subject: str
    message: str
    situation_number: int | None = None
