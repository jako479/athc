"""Validate a `GamePlan` against a `Rules` set, using a `PlayPool` to resolve
each play's category and attributes.

`validate_gameplan` is the entry point. Attribute caps read the typed fields the
playpool sets on each record from its play file: offense `qb_run` / `rollout`
(bool) and `pass_logic` (`PassLogic.TIMED`); defense `defensive_front`
(`DefensiveFront.TWO_DL`, the Run-and-Shoot front).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from fractions import Fraction

from athc.fbpro98_gameplan import GamePlan
from athc.fbpro98_play import DefensiveFront, resolve_category
from athc.gameplan.model import RuleName, RuleViolation
from athc.gameplan.rules import DefenseCategoryRule, OffenseCategoryRule, Rules
from athc.playpool import (
    DefensivePlay,
    OffensivePlay,
    PassLogic,
    Play,
    PlayPool,
)


def validate_gameplan(
    gameplan: GamePlan, rules: Rules, play_pool: PlayPool
) -> tuple[RuleViolation, ...]:
    """Run every validator against `gameplan` and return the combined report."""
    violations: list[RuleViolation] = []

    resolved, name_violations = _resolve_normal_plays(gameplan, play_pool)
    violations.extend(name_violations)
    by_category = _group_by_category(resolved)

    if gameplan.is_offense:
        violations.extend(_validate_offense(by_category, rules.offense_categories))
        violations.extend(
            _validate_allowed(
                by_category, rules.allowed_offensive_categories, "Offensive"
            )
        )
    else:
        violations.extend(_validate_defense(by_category, rules.defense_categories))
        violations.extend(
            _validate_allowed(
                by_category, rules.allowed_defensive_categories, "Defensive"
            )
        )

    violations.extend(
        _validate_special_categories(gameplan, rules.required_special_categories)
    )
    if rules.custom_special_play_required:
        violations.extend(
            _validate_custom_special_plays(gameplan, rules.required_special_categories)
        )

    return tuple(violations)


def _resolve_normal_plays(
    gameplan: GamePlan, play_pool: PlayPool
) -> tuple[list[Play], list[RuleViolation]]:
    """Resolve each filled normal slot against the pool, reporting duplicate and
    unresolved plays. Unresolved plays are dropped from category counts."""
    resolved: list[Play] = []
    violations: list[RuleViolation] = []
    seen: dict[str, int] = {}

    for slot, play in enumerate(gameplan.normal_plays):
        if play is None:
            continue
        upper = play.name.upper()
        if upper in seen:
            violations.append(
                RuleViolation(
                    rule_name=RuleName.DUPLICATE_PLAY,
                    message=(
                        f"Duplicate play '{play.name}' at {_slot_label(slot)} "
                        f"(already at {_slot_label(seen[upper])})"
                    ),
                )
            )
        else:
            seen[upper] = slot

        record = play_pool.find_by_name(play.name)
        if record is None:
            violations.append(
                RuleViolation(
                    rule_name=RuleName.UNRESOLVED_PLAY,
                    message=f"Play '{play.name}' at {_slot_label(slot)} "
                    "is not in the play pool",
                )
            )
            continue
        resolved.append(record)

    return resolved, violations


def _validate_offense(
    by_category: Mapping[str, list[Play]],
    category_rules: Mapping[str, OffenseCategoryRule],
) -> list[RuleViolation]:
    violations: list[RuleViolation] = []

    for category, rule in category_rules.items():
        plays = by_category.get(category, [])
        if not plays:
            if rule.required:
                violations.append(
                    RuleViolation(
                        RuleName.CATEGORY_REQUIRED,
                        f"Required offensive category '{category}' has no plays",
                        category,
                    )
                )
            continue

        if len(plays) < rule.min_count:
            violations.append(
                RuleViolation(
                    RuleName.CATEGORY_MIN_COUNT,
                    f"Offensive category '{category}' has {len(plays)} plays; "
                    f"requires at least {rule.min_count}.",
                    category,
                )
            )

        if rule.max_count is not None and len(plays) > rule.max_count:
            violations.append(
                RuleViolation(
                    RuleName.CATEGORY_MAX_COUNT,
                    f"Offensive category '{category}' has {len(plays)} plays; "
                    f"allows at most {rule.max_count}.",
                    category,
                )
            )

        qb_runs = sum(1 for p in plays if isinstance(p, OffensivePlay) and p.qb_run)
        cap = _cap_exceeded(
            qb_runs,
            len(plays),
            rule.max_qb_runs_count,
            rule.max_qb_runs_ratio,
            rule.max_qb_runs_percent,
        )
        if cap is not None:
            violations.append(
                RuleViolation(
                    RuleName.CATEGORY_MAX_QB_RUNS,
                    f"Offensive category '{category}' has {qb_runs} of "
                    f"{len(plays)} QB runs; allows at most {cap}.",
                    category,
                )
            )

        rollouts = sum(1 for p in plays if isinstance(p, OffensivePlay) and p.rollout)
        cap = _cap_exceeded(
            rollouts,
            len(plays),
            rule.max_rollouts_count,
            rule.max_rollouts_ratio,
            rule.max_rollouts_percent,
        )
        if cap is not None:
            violations.append(
                RuleViolation(
                    RuleName.CATEGORY_MAX_ROLLOUTS,
                    f"Offensive category '{category}' has {rollouts} of "
                    f"{len(plays)} rollouts; allows at most {cap}.",
                    category,
                )
            )

        timed = sum(
            1
            for p in plays
            if isinstance(p, OffensivePlay) and p.pass_logic == PassLogic.TIMED
        )
        cap = _cap_exceeded(
            timed,
            len(plays),
            rule.max_timed_count,
            rule.max_timed_ratio,
            rule.max_timed_percent,
        )
        if cap is not None:
            violations.append(
                RuleViolation(
                    RuleName.CATEGORY_MAX_TIMED,
                    f"Offensive category '{category}' has {timed} of "
                    f"{len(plays)} timed passes; allows at most {cap}.",
                    category,
                )
            )

    return violations


def _validate_defense(
    by_category: Mapping[str, list[Play]],
    category_rules: Mapping[str, DefenseCategoryRule],
) -> list[RuleViolation]:
    violations: list[RuleViolation] = []

    for category, rule in category_rules.items():
        plays = by_category.get(category, [])
        if not plays:
            if rule.required:
                violations.append(
                    RuleViolation(
                        RuleName.CATEGORY_REQUIRED,
                        f"Required defensive category '{category}' has no plays",
                        category,
                    )
                )
            continue

        if len(plays) < rule.min_count:
            violations.append(
                RuleViolation(
                    RuleName.CATEGORY_MIN_COUNT,
                    f"Defensive category '{category}' has {len(plays)} plays; "
                    f"requires at least {rule.min_count}.",
                    category,
                )
            )

        if rule.max_count is not None and len(plays) > rule.max_count:
            violations.append(
                RuleViolation(
                    RuleName.CATEGORY_MAX_COUNT,
                    f"Defensive category '{category}' has {len(plays)} plays; "
                    f"allows at most {rule.max_count}.",
                    category,
                )
            )

        two_dl = sum(
            1
            for p in plays
            if isinstance(p, DefensivePlay)
            and p.defensive_front == DefensiveFront.TWO_DL
        )
        cap = _cap_exceeded(
            two_dl,
            len(plays),
            rule.max_two_dl_count,
            rule.max_two_dl_ratio,
            rule.max_two_dl_percent,
        )
        if cap is not None:
            violations.append(
                RuleViolation(
                    RuleName.CATEGORY_MAX_TWO_DL,
                    f"Defensive category '{category}' has {two_dl} of "
                    f"{len(plays)} 2-DL plays; allows at most {cap}.",
                    category,
                )
            )

    return violations


def _cap_exceeded(
    matched: int,
    total: int,
    max_count: int | None,
    max_ratio: Fraction | None,
    max_percent: int | None,
) -> str | None:
    """Apply whichever cap form the rules file set (at most one), and return it
    formatted for the message when it is exceeded. Ratio and percent compare the
    exact play ratio, so nothing rounds."""
    if max_count is not None and matched > max_count:
        return str(max_count)
    if max_ratio is not None and Fraction(matched, total) > max_ratio:
        return str(max_ratio)
    if max_percent is not None and Fraction(matched, total) > Fraction(
        max_percent, 100
    ):
        return f"{max_percent}%"
    return None


def _validate_allowed(
    by_category: Mapping[str, list[Play]], allowed: frozenset[str], side: str
) -> list[RuleViolation]:
    """When the rules list the allowed categories, a gameplan may contain plays
    in no other category. An empty list allows every category."""
    if not allowed:
        return []
    return [
        RuleViolation(
            RuleName.CATEGORY_NOT_ALLOWED,
            f"{side} category '{category}' is not allowed; has {len(plays)} play(s).",
            category,
        )
        for category, plays in sorted(by_category.items())
        if category not in allowed
    ]


def _validate_special_categories(
    gameplan: GamePlan, required: frozenset[int]
) -> list[RuleViolation]:
    """Each required special category (1-10) must have a custom play; the stock
    play is always there, so it never counts."""
    violations: list[RuleViolation] = []
    for category in sorted(required):
        if gameplan.special_plays[category - 1].custom is None:
            name = _special_name(gameplan, category)
            violations.append(
                RuleViolation(
                    RuleName.SPECIAL_CATEGORY_REQUIRED,
                    f"Required special category '{name}' has no custom play",
                    name,
                )
            )
    return violations


def _validate_custom_special_plays(
    gameplan: GamePlan, required: frozenset[int]
) -> list[RuleViolation]:
    """A populated special category must use its custom slot. Only categories
    that have one are checked; the clock categories are stock-only. A required
    category is skipped: the required-special rule already reports it."""
    violations: list[RuleViolation] = []
    for category in GamePlan.CUSTOM_SPECIAL_CATEGORIES:
        if category in required:
            continue
        slot = gameplan.special_plays[category - 1]
        if slot.stock is not None and slot.custom is None:
            name = _special_name(gameplan, category)
            violations.append(
                RuleViolation(
                    RuleName.CUSTOM_SPECIAL_PLAY_REQUIRED,
                    f"Special category '{name}' uses a stock play; "
                    "a custom play is required",
                    name,
                )
            )
    return violations


def _special_name(gameplan: GamePlan, category: int) -> str:
    """The gameplan's side's game name for special slot `category` (offense
    "Kickoff", defense "Kick Return")."""
    return resolve_category(1 if gameplan.is_offense else 0, category, 0).long


def _group_by_category(
    records: Iterable[Play],
) -> dict[str, list[Play]]:
    grouped: dict[str, list[Play]] = {}
    for record in records:
        grouped.setdefault(record.category.long, []).append(record)
    return grouped


def _slot_label(slot: int) -> str:
    """Format a 0-based normal slot as `slot N (G-C)` — 1-based number, then the
    in-game grid position (group 1..16 of 4, column 1..4)."""
    return f"slot {slot + 1} ({slot // 4 + 1}-{slot % 4 + 1})"


__all__ = ["validate_gameplan"]
