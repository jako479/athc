"""Validate and diff FbPro98 coaching profiles (.prf) against external league rules."""

from athc.profile.compat import (
    CompatIssue,
    CompatKind,
    check_gameplan_compatibility,
    gameplan_extra_categories,
)
from athc.profile.diff import (
    ProfileDiff,
    ScalarChange,
    SituationChange,
    SlotChange,
    diff_profiles,
)
from athc.profile.display import (
    category_label,
    category_name,
    pat_label,
    situation_label,
)
from athc.profile.errors import ProfileTypeMismatchError
from athc.profile.model import RuleName, RuleViolation
from athc.profile.rules import (
    DEFENSE_CATEGORIES,
    OFFENSE_CATEGORIES,
    PercentBound,
    ProfileRules,
    RulesFileError,
    SituationRule,
    SubstitutionRule,
    load_rules,
)
from athc.profile.validators import validate_profile
from athc.profile.writer import ProfileWriter

__all__ = [
    "DEFENSE_CATEGORIES",
    "OFFENSE_CATEGORIES",
    "CompatIssue",
    "CompatKind",
    "PercentBound",
    "ProfileDiff",
    "ProfileRules",
    "ProfileTypeMismatchError",
    "ProfileWriter",
    "RuleName",
    "RuleViolation",
    "RulesFileError",
    "ScalarChange",
    "SituationChange",
    "SituationRule",
    "SlotChange",
    "SubstitutionRule",
    "category_label",
    "category_name",
    "check_gameplan_compatibility",
    "diff_profiles",
    "gameplan_extra_categories",
    "load_rules",
    "pat_label",
    "situation_label",
    "validate_profile",
]
