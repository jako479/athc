"""Validators that surface rule violations in a `Profile`.

Each validator returns a list of `RuleViolation`; `validate_profile` is the public
entry point. Two whitelists apply to every situation and every PAT situation:
the game's (`Profile.valid_categories` / `valid_pat_categories`, always) and
the league's (the side's top-level allowed list, when non-empty). A category
outside the game's is invalid, and counts for nothing else; a valid one outside
the league's is banned. Thresholds come from the supplied `ProfileRules`; the
built-in policies are the game's whitelist, the PAT that selects no category
and the min-categories exemption (below). A situation is also checked against
every rule it matches: `allowed` sets intersect, `disallowed` sets union with
the league's banned categories, `mandatory` requirements accumulate, and
`min_categories` takes the strictest (highest) value, falling back to the rule
set's baseline.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from athc.fbpro98_profile import Profile, ProfileCategory, ProfileType
from athc.plural import count_noun
from athc.profile.display import category_name
from athc.profile.model import RuleName, RuleViolation
from athc.profile.rules import (
    SUBSTITUTION_POSITIONS,
    PercentBound,
    ProfileRules,
    SituationRule,
)

# Categories exempt from min_categories: a situation that uses only these is never
# flagged for too few categories. Built in (not rules-driven): kick (FG/PAT) and
# punt on both sides, plus run-clock on offense; fakes are never exempt.
OFFENSE_EXEMPT_CATEGORIES: Final = frozenset(
    {
        ProfileCategory.FIELD_GOAL_PAT,
        ProfileCategory.PUNT,
        ProfileCategory.RUN_CLOCK,
    }
)
DEFENSE_EXEMPT_CATEGORIES: Final = frozenset(
    {ProfileCategory.FIELD_GOAL_PAT, ProfileCategory.PUNT}
)


def validate_profile(
    profile: Profile, rules: ProfileRules
) -> tuple[RuleViolation, ...]:
    """Run every validator against `profile` and return the combined report."""
    violations: list[RuleViolation] = []
    violations.extend(_validate_audibles(profile, rules))
    violations.extend(_validate_substitutions(profile, rules))
    violations.extend(_validate_situations(profile, rules))
    violations.extend(_validate_pat_situations(profile, rules))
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
    side only (the other side's groups are unused). Each side (out/in)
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
class _Side:
    """What a profile's side brings to each of its situations: the side's rule
    names and the league's rules for it."""

    profile_type: ProfileType
    invalid: RuleName
    allowed: RuleName
    disallowed: RuleName
    mandatory: RuleName
    min_categories: RuleName
    no_category: RuleName
    rules: tuple[SituationRule, ...]
    """The league's situation rules for this side."""

    whitelist: frozenset[ProfileCategory]
    """The league's top-level allowed list; empty enforces nothing."""

    exempt: frozenset[ProfileCategory]

    def league_banned(
        self, valid: frozenset[ProfileCategory]
    ) -> frozenset[ProfileCategory]:
        """The categories of `valid` the league's whitelist leaves out."""
        return valid - self.whitelist if self.whitelist else frozenset()


def _side(profile: Profile, rules: ProfileRules) -> _Side:
    if profile.is_offense:
        return _Side(
            profile_type=profile.profile_type,
            invalid=RuleName.OFFENSE_INVALID_CATEGORY,
            allowed=RuleName.OFFENSE_ALLOWED_CATEGORIES,
            disallowed=RuleName.OFFENSE_DISALLOWED_CATEGORY,
            mandatory=RuleName.OFFENSE_MANDATORY_CATEGORY,
            min_categories=RuleName.OFFENSE_MIN_CATEGORIES,
            no_category=RuleName.OFFENSE_NO_CATEGORY,
            rules=rules.offense_situations,
            whitelist=rules.offense_allowed_categories,
            exempt=OFFENSE_EXEMPT_CATEGORIES,
        )
    return _Side(
        profile_type=profile.profile_type,
        invalid=RuleName.DEFENSE_INVALID_CATEGORY,
        allowed=RuleName.DEFENSE_ALLOWED_CATEGORIES,
        disallowed=RuleName.DEFENSE_DISALLOWED_CATEGORY,
        mandatory=RuleName.DEFENSE_MANDATORY_CATEGORY,
        min_categories=RuleName.DEFENSE_MIN_CATEGORIES,
        no_category=RuleName.DEFENSE_NO_CATEGORY,
        rules=rules.defense_situations,
        whitelist=rules.defense_allowed_categories,
        exempt=DEFENSE_EXEMPT_CATEGORIES,
    )


def _validate_situations(profile: Profile, rules: ProfileRules) -> list[RuleViolation]:
    side = _side(profile, rules)
    valid = profile.valid_categories
    league_banned = side.league_banned(valid)

    violations: list[RuleViolation] = []
    for number, state, situation in profile.iter_situations():
        subject = f"Situation {number}"
        used = situation.category_weights.categories_with_weight()
        cats = _valid_only(used, valid)
        if len(cats) != len(used):
            violations.append(_invalid(side, subject, used, valid, number))
        matching = [
            rule
            for rule in side.rules
            if rule.matches(
                state.minutes_remaining,
                state.down,
                state.yards_to_go,
                state.field_position,
            )
        ]
        violations.extend(
            _check_situation(number, cats, matching, league_banned, side, rules)
        )
    return violations


def _validate_pat_situations(
    profile: Profile, rules: ProfileRules
) -> list[RuleViolation]:
    """Each PAT situation against the two whitelists; the league's situation
    rules have no PAT filter, so none applies. A PAT that selects no category
    is an error whatever the rules."""
    side = _side(profile, rules)
    valid = profile.valid_pat_categories
    league_banned = side.league_banned(valid)

    violations: list[RuleViolation] = []
    for number, _, pat in profile.iter_pat_situations():
        subject = f"PAT situation {number}"
        used = pat.category_weights.categories_with_weight()
        if not used:
            violations.append(
                RuleViolation(side.no_category, subject, "No category selected.")
            )
            continue
        cats = _valid_only(used, valid)
        if len(cats) != len(used):
            violations.append(_invalid(side, subject, used, valid))
        banned = cats & league_banned
        if banned:
            violations.append(_banned(side, subject, banned))
    return violations


def _valid_only(
    used: frozenset[int], valid: frozenset[ProfileCategory]
) -> frozenset[ProfileCategory]:
    """The used categories the side can call: only these count toward a rule."""
    return frozenset(category for category in valid if category in used)


def _invalid(
    side: _Side,
    subject: str,
    used: frozenset[int],
    valid: frozenset[ProfileCategory],
    situation_number: int | None = None,
) -> RuleViolation:
    """The violation for the used categories outside the game's whitelist."""
    invalid = frozenset(category for category in used if category not in valid)
    return RuleViolation(
        side.invalid,
        subject,
        f"Uses invalid categories: {_category_list(invalid, side.profile_type)}.",
        situation_number=situation_number,
    )


def _banned(
    side: _Side,
    subject: str,
    banned: frozenset[ProfileCategory],
    situation_number: int | None = None,
) -> RuleViolation:
    return RuleViolation(
        side.disallowed,
        subject,
        f"Uses banned categories: {_category_list(banned, side.profile_type)}.",
        situation_number=situation_number,
    )


def _check_situation(
    n: int,
    cats: frozenset[ProfileCategory],
    matching: list[SituationRule],
    league_banned: frozenset[ProfileCategory],
    side: _Side,
    rules: ProfileRules,
) -> list[RuleViolation]:
    """One situation's valid categories against the league's rules."""
    violations: list[RuleViolation] = []
    subject = f"Situation {n}"

    disallowed = league_banned.union(*(rule.disallowed_categories for rule in matching))
    used_disallowed = cats & disallowed
    if used_disallowed:
        violations.append(_banned(side, subject, used_disallowed, n))

    allowed_sets = [
        rule.allowed_categories
        for rule in matching
        if rule.allowed_categories is not None
    ]
    if allowed_sets:
        effective = frozenset.intersection(*allowed_sets)
        bad = cats - effective
        if bad:
            names = _category_list(bad, side.profile_type)
            violations.append(
                RuleViolation(
                    side.allowed,
                    subject,
                    f"Uses disallowed categories: {names}.",
                    situation_number=n,
                )
            )

    seen: set[frozenset[ProfileCategory]] = set()
    for rule in matching:
        for alternative in rule.mandatory_alternatives:
            if alternative in seen:
                continue
            seen.add(alternative)
            if not (cats & alternative):
                names = _category_list(alternative, side.profile_type)
                violations.append(
                    RuleViolation(
                        side.mandatory,
                        subject,
                        f"Missing a mandatory category (one of: {names}).",
                        situation_number=n,
                    )
                )

    side_min = max(
        [rules.min_categories]
        + [r.min_categories for r in matching if r.min_categories is not None]
    )
    waive = bool(cats) and cats.issubset(side.exempt)
    if not waive and len(cats) < side_min:
        violations.append(
            RuleViolation(
                side.min_categories,
                subject,
                f"{count_noun(len(cats), 'category', 'categories')} with non-zero "
                f"weight; requires {side_min}.",
                situation_number=n,
            )
        )
    return violations


def _category_list(categories: frozenset[int], profile_type: ProfileType) -> str:
    """The categories' names in category order."""
    return ", ".join(
        category_name(category, profile_type) for category in sorted(categories)
    )


__all__ = [
    "DEFENSE_EXEMPT_CATEGORIES",
    "OFFENSE_EXEMPT_CATEGORIES",
    "validate_profile",
]
