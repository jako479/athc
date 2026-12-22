"""Validate a `GamePlan` against a `Rules` set, using a `PlayPool` to resolve
each play's category and attributes.

`validate_gameplan` is the entry point. Each custom play is looked up at the
path the game plan saved for it (`athc.gameplan.plays`); a play that is not
there, cannot be read, is for the other side or is the wrong kind for its slot
is reported and counts for nothing else, and a play whose category changed is
reported and counted by its play file. Attribute caps read the typed fields the
playpool sets on each record from its play file: offense `qb_run` / `rollout`
(bool) and `pass_logic` (`PassLogic.TIMED`); defense `defensive_front`
(`DefensiveFront.TWO_DL`, the Run-and-Shoot front).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from fractions import Fraction

from athc.fbpro98_gameplan import CustomPlayRef, GamePlan, normal_slot_label
from athc.fbpro98_play import DefensiveFront, resolve_category
from athc.gameplan.model import RuleName, RuleViolation
from athc.gameplan.plays import PlanPlay, PlayProblem, find_play, loaded_gameplan
from athc.gameplan.rules import DefenseCategoryRule, OffenseCategoryRule, Rules
from athc.playpool import (
    DefensivePlay,
    OffensivePlay,
    PassLogic,
    Play,
    PlayPool,
)
from athc.plural import count_noun


def validate_gameplan(
    gameplan: GamePlan, rules: Rules, play_pool: PlayPool
) -> tuple[RuleViolation, ...]:
    """Run every validator against `gameplan` and return the combined report."""
    violations: list[RuleViolation] = []

    resolved, play_violations = _resolve_normal_plays(gameplan, play_pool)
    violations.extend(play_violations)
    violations.extend(_resolve_special_plays(gameplan, play_pool))
    by_category = _group_by_category(resolved)

    if gameplan.is_offense:
        violations.extend(_validate_offense(by_category, rules.offense_categories))
        violations.extend(
            _validate_allowed(by_category, rules.allowed_offensive_categories)
        )
    else:
        violations.extend(_validate_defense(by_category, rules.defense_categories))
        violations.extend(
            _validate_allowed(by_category, rules.allowed_defensive_categories)
        )

    # A special play that cannot be used fills no slot, as a normal one
    # counts toward no category.
    loaded = loaded_gameplan(gameplan, play_pool)
    violations.extend(
        _validate_special_categories(loaded, rules.required_special_categories)
    )
    if rules.custom_special_play_required:
        violations.extend(
            _validate_custom_special_plays(loaded, rules.required_special_categories)
        )

    return tuple(violations)


def _resolve_normal_plays(
    gameplan: GamePlan, play_pool: PlayPool
) -> tuple[list[Play], list[RuleViolation]]:
    """Look up each filled normal slot's play at its saved path in the pool,
    reporting each duplicate play and each play with a problem. The plays
    returned are the ones that can be used, each counted by its play file's
    category; the rest count toward no category."""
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
                    RuleName.DUPLICATE_PLAY,
                    play.name,
                    f"Duplicate in {_slot_label(slot)}; "
                    f"already in {_slot_label(seen[upper])}.",
                )
            )
        else:
            seen[upper] = slot

        if not isinstance(play, CustomPlayRef):  # a stock play has no file
            violations.append(
                RuleViolation(
                    RuleName.UNRESOLVED_PLAY,
                    play.name,
                    f"In {_slot_label(slot)} but not in the play pool.",
                )
            )
            continue
        found = find_play(
            play, play_pool, is_offense=gameplan.is_offense, normal_slot=slot
        )
        violation = _problem_violation(found)
        if violation is not None:
            violations.append(violation)
        if found.usable and found.record is not None:
            resolved.append(found.record)

    return resolved, violations


def _resolve_special_plays(
    gameplan: GamePlan, play_pool: PlayPool
) -> list[RuleViolation]:
    """Look up each custom special play at its saved path in the pool,
    reporting each one with a problem."""
    violations: list[RuleViolation] = []
    for category, play in zip(
        GamePlan.CUSTOM_SPECIAL_CATEGORIES, gameplan.custom_special_plays, strict=True
    ):
        if play is None:
            continue
        found = find_play(
            play, play_pool, is_offense=gameplan.is_offense, special_category=category
        )
        violation = _problem_violation(found)
        if violation is not None:
            violations.append(violation)
    return violations


def _problem_violation(play: PlanPlay) -> RuleViolation | None:
    """The violation for what is wrong with one custom play, if anything."""
    problem = play.problem
    if problem is None:
        return None
    name = play.ref.name
    where = _where(play)
    match problem:
        case PlayProblem.MISSING:
            return RuleViolation(
                RuleName.UNRESOLVED_PLAY,
                name,
                f"{where}, but {play.ref.filename} does not exist.",
            )
        case PlayProblem.UNREADABLE:
            return RuleViolation(
                RuleName.UNRESOLVED_PLAY,
                name,
                f"{where}, but {play.ref.filename} cannot be read.",
            )
        case PlayProblem.WRONG_KIND:
            kind = "a" if play.normal_slot is not None else "not a"
            return RuleViolation(
                RuleName.UNUSABLE_PLAY, name, f"{where}, but it is {kind} special play."
            )
        case PlayProblem.WRONG_SIDE:
            side = "a defensive" if play.is_offense else "an offensive"
            return RuleViolation(
                RuleName.UNUSABLE_PLAY, name, f"{where}, but it is {side} play."
            )
        case PlayProblem.CATEGORY_CHANGED:
            file_category = play.file_category
            assert file_category is not None  # a changed category has its file
            return RuleViolation(
                RuleName.CATEGORY_CHANGED,
                name,
                f"{play.saved_category.long} in the game plan, "
                f"but {file_category.long} in the play file.",
            )


def _where(play: PlanPlay) -> str:
    """Where a custom play is in its game plan, to start a message: `In slot
    1 (1-1)`, or `In the Kickoff slot`."""
    if play.normal_slot is not None:
        return f"In {_slot_label(play.normal_slot)}"
    return f"In the {play.saved_category.long} slot"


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
                        category,
                        "Required, but has no plays.",
                    )
                )
            continue

        if len(plays) < rule.min_count:
            violations.append(
                RuleViolation(
                    RuleName.CATEGORY_MIN_COUNT,
                    category,
                    f"{count_noun(len(plays), 'play')}; "
                    f"requires at least {rule.min_count}.",
                )
            )

        if rule.max_count is not None and len(plays) > rule.max_count:
            violations.append(
                RuleViolation(
                    RuleName.CATEGORY_MAX_COUNT,
                    category,
                    f"{count_noun(len(plays), 'play')}; "
                    f"allows at most {rule.max_count}.",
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
                    category,
                    f"{qb_runs} of {len(plays)} QB runs; allows at most {cap}.",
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
                    category,
                    f"{rollouts} of {len(plays)} rollouts; allows at most {cap}.",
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
                    category,
                    f"{timed} of {len(plays)} timed passes; allows at most {cap}.",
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
                        category,
                        "Required, but has no plays.",
                    )
                )
            continue

        if len(plays) < rule.min_count:
            violations.append(
                RuleViolation(
                    RuleName.CATEGORY_MIN_COUNT,
                    category,
                    f"{count_noun(len(plays), 'play')}; "
                    f"requires at least {rule.min_count}.",
                )
            )

        if rule.max_count is not None and len(plays) > rule.max_count:
            violations.append(
                RuleViolation(
                    RuleName.CATEGORY_MAX_COUNT,
                    category,
                    f"{count_noun(len(plays), 'play')}; "
                    f"allows at most {rule.max_count}.",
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
                    category,
                    f"{two_dl} of {len(plays)} 2-DL plays; allows at most {cap}.",
                )
            )

    return violations


def _cap_exceeded(
    matched: int,
    total: int,
    max_count: int | None,
    max_ratio: Fraction | None,
    max_percent: int | None,
) -> int | None:
    """Apply whichever cap form the rules file set (at most one), and return the
    number of plays it allows when `matched` is over it, else None. A ratio or
    percent allows the whole plays it covers of `total`; the comparison is exact,
    so nothing rounds up."""
    if max_count is not None:
        allowed = max_count
    elif max_ratio is not None:
        allowed = math.floor(total * max_ratio)
    elif max_percent is not None:
        allowed = total * max_percent // 100
    else:
        return None
    return allowed if matched > allowed else None


def _validate_allowed(
    by_category: Mapping[str, list[Play]], allowed: frozenset[str]
) -> list[RuleViolation]:
    """When the rules list the allowed categories, a gameplan may contain plays
    in no other category. An empty list allows every category."""
    if not allowed:
        return []
    return [
        RuleViolation(
            RuleName.CATEGORY_NOT_ALLOWED,
            category,
            f"Not allowed; has {count_noun(len(plays), 'play')}.",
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
                    name,
                    "Required, but has no custom play.",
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
                    name,
                    "Uses a stock play; a custom play is required.",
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
    game's `group-column` name for it."""
    return f"slot {slot + 1} ({normal_slot_label(slot)})"


__all__ = ["validate_gameplan"]
