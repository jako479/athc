"""Validators that surface rule violations in a `Profile`.

Each validator returns a list of `RuleViolation`; `validate_profile` is the public
entry point. Thresholds come from the supplied `ProfileRules`; the only built-in
policy is the min-categories exemption (below). A situation is checked against
every rule it matches: `allowed` sets intersect, `disallowed` sets union,
`mandatory` requirements accumulate, and `min_categories` takes the strictest
(highest) value, falling back to the rule set's baseline. The side's top-level
allowed list, when non-empty, adds every in-scope category it leaves out to
each situation's banned set.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from athc.fbpro98_profile import CategoryWeights, Profile, ProfileType
from athc.plural import count_noun
from athc.profile.display import category_name
from athc.profile.model import RuleName, RuleViolation
from athc.profile.rules import (
    DEFENSE_LIST_SCOPE,
    FIELD_GOAL_PAT,
    OFFENSE_LIST_SCOPE,
    PUNT,
    RUN_CLOCK,
    SUBSTITUTION_POSITIONS,
    PercentBound,
    ProfileRules,
    SituationRule,
)

# Categories exempt from min_categories: a situation that uses only these is never
# flagged for too few categories. Built in (not rules-driven): kick (FG/PAT) and
# punt on both sides, plus run-clock on offense; fakes are never exempt.
OFFENSE_EXEMPT_CATEGORIES: Final = frozenset({FIELD_GOAL_PAT, PUNT, RUN_CLOCK})
DEFENSE_EXEMPT_CATEGORIES: Final = frozenset({FIELD_GOAL_PAT, PUNT})


def validate_profile(
    profile: Profile, rules: ProfileRules
) -> tuple[RuleViolation, ...]:
    """Run every validator against `profile` and return the combined report."""
    violations: list[RuleViolation] = []
    violations.extend(_validate_audibles(profile, rules))
    violations.extend(_validate_substitutions(profile, rules))
    violations.extend(_validate_situations(profile, rules))
    return tuple(violations)


# ---------------------------------------------------------------------------
# Profile-wide validators
# ---------------------------------------------------------------------------


def _validate_audibles(profile: Profile, rules: ProfileRules) -> list[RuleViolation]:
    if rules.audibles_allowed or not profile.use_audibles:
        return []
    return [
        RuleViolation(RuleName.AUDIBLES_UNCHECKED, "Audibles", "Must be unchecked.")
    ]


# Substitution position label -> the SubstitutionSettings attribute it checks.
_SUBSTITUTION_ATTR = {
    "OL": "offensive_linemen",
    "QB": "quarterbacks",
    "RB": "running_backs",
    "WR": "receivers",
    "K": "kickers",
    "DL": "defensive_linemen",
    "LB": "linebackers",
    "DB": "defensive_backs",
}


def _validate_substitutions(
    profile: Profile, rules: ProfileRules
) -> list[RuleViolation]:
    """Check each configured position group against the profile, for the profile's
    side only (the other side's groups aren't user-editable). Each side (out/in)
    that breaks its bound is its own violation."""
    side = "offense" if profile.is_offense else "defense"
    violations: list[RuleViolation] = []
    for position, required in rules.substitutions.items():
        display, pos_side = SUBSTITUTION_POSITIONS[position]
        if pos_side != side:
            continue
        actual = getattr(profile.substitutions, _SUBSTITUTION_ATTR[position])
        for key, bound, value in (
            ("Out percent", required.out_percent, actual.out_percent),
            ("In percent", required.in_percent, actual.in_percent),
        ):
            unmet = _unmet_bound(bound, value)
            if unmet is not None:
                violations.append(
                    RuleViolation(
                        RuleName.SUBSTITUTION,
                        display,
                        f"{key} must be {unmet}, got {value}.",
                    )
                )
    return violations


def _unmet_bound(bound: PercentBound, value: int) -> str | None:
    """The requirement `value` breaks — `75`, `>= 70` or `<= 90` — or None if met."""
    if bound.exact is not None and value != bound.exact:
        return str(bound.exact)
    if bound.minimum is not None and value < bound.minimum:
        return f">= {bound.minimum}"
    if bound.maximum is not None and value > bound.maximum:
        return f"<= {bound.maximum}"
    return None


# ---------------------------------------------------------------------------
# Per-situation validators
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _SideRuleNames:
    allowed: RuleName
    disallowed: RuleName
    mandatory: RuleName
    min_categories: RuleName


_OFFENSE_NAMES = _SideRuleNames(
    allowed=RuleName.OFFENSE_ALLOWED_CATEGORIES,
    disallowed=RuleName.OFFENSE_DISALLOWED_CATEGORY,
    mandatory=RuleName.OFFENSE_MANDATORY_CATEGORY,
    min_categories=RuleName.OFFENSE_MIN_CATEGORIES,
)
_DEFENSE_NAMES = _SideRuleNames(
    allowed=RuleName.DEFENSE_ALLOWED_CATEGORIES,
    disallowed=RuleName.DEFENSE_DISALLOWED_CATEGORY,
    mandatory=RuleName.DEFENSE_MANDATORY_CATEGORY,
    min_categories=RuleName.DEFENSE_MIN_CATEGORIES,
)


def _validate_situations(profile: Profile, rules: ProfileRules) -> list[RuleViolation]:
    if profile.is_offense:
        side_rules = rules.offense_situations
        exempt = OFFENSE_EXEMPT_CATEGORIES
        scope, allowed = OFFENSE_LIST_SCOPE, rules.offense_allowed_categories
        names = _OFFENSE_NAMES
    else:
        side_rules = rules.defense_situations
        exempt = DEFENSE_EXEMPT_CATEGORIES
        scope, allowed = DEFENSE_LIST_SCOPE, rules.defense_allowed_categories
        names = _DEFENSE_NAMES
    # An empty allowed list enforces nothing; otherwise every in-scope category
    # it leaves out is banned in every situation.
    disallowed = scope - allowed if allowed else frozenset()

    violations: list[RuleViolation] = []
    for number, state, situation in profile.iter_situations():
        cats = _categories_with_weight(situation.category_weights)
        matching = [
            rule
            for rule in side_rules
            if rule.matches(
                state.minutes_remaining,
                state.down,
                state.yards_to_go,
                state.field_position,
            )
        ]
        violations.extend(
            _check_situation(
                number,
                cats,
                matching,
                disallowed,
                exempt,
                names,
                rules,
                profile.profile_type,
            )
        )
    return violations


def _check_situation(
    n: int,
    cats: frozenset[int],
    matching: list[SituationRule],
    disallowed: frozenset[int],
    exempt: frozenset[int],
    names: _SideRuleNames,
    rules: ProfileRules,
    profile_type: ProfileType,
) -> list[RuleViolation]:
    violations: list[RuleViolation] = []
    subject = f"Situation {n}"

    disallowed = disallowed.union(*(rule.disallowed_categories for rule in matching))
    used_disallowed = cats & disallowed
    if used_disallowed:
        violations.append(
            RuleViolation(
                names.disallowed,
                subject,
                "Uses banned categories: "
                f"{_category_list(used_disallowed, profile_type)}.",
                situation_number=n,
            )
        )

    allowed_sets = [
        rule.allowed_categories
        for rule in matching
        if rule.allowed_categories is not None
    ]
    if allowed_sets:
        effective = frozenset.intersection(*allowed_sets)
        bad = cats - effective
        if bad:
            violations.append(
                RuleViolation(
                    names.allowed,
                    subject,
                    f"Uses disallowed categories: {_category_list(bad, profile_type)}.",
                    situation_number=n,
                )
            )

    seen: set[frozenset[int]] = set()
    for rule in matching:
        for alternative in rule.mandatory_alternatives:
            if alternative in seen:
                continue
            seen.add(alternative)
            if not (cats & alternative):
                violations.append(
                    RuleViolation(
                        names.mandatory,
                        subject,
                        "Missing a mandatory category "
                        f"(one of: {_category_list(alternative, profile_type)}).",
                        situation_number=n,
                    )
                )

    side_min = max(
        [rules.min_categories]
        + [r.min_categories for r in matching if r.min_categories is not None]
    )
    waive = bool(cats) and cats.issubset(exempt)
    if not waive and len(cats) < side_min:
        violations.append(
            RuleViolation(
                names.min_categories,
                subject,
                f"{count_noun(len(cats), 'category', 'categories')} with non-zero "
                f"weight; requires {side_min}.",
                situation_number=n,
            )
        )
    return violations


def _category_list(codes: frozenset[int], profile_type: ProfileType) -> str:
    """The categories' names in code order, each name once: defense names one
    pass group for its three directions."""
    names = [category_name(code, profile_type) for code in sorted(codes)]
    return ", ".join(dict.fromkeys(names))


def _categories_with_weight(weights: CategoryWeights) -> frozenset[int]:
    """Distinct play-category codes that appear with weight > 0."""
    return frozenset(
        cat
        for cat, weight in (
            (weights.play_category1, weights.weight1),
            (weights.play_category2, weights.weight2),
            (weights.play_category3, weights.weight3),
        )
        if weight > 0
    )


__all__ = [
    "DEFENSE_EXEMPT_CATEGORIES",
    "OFFENSE_EXEMPT_CATEGORIES",
    "validate_profile",
]
