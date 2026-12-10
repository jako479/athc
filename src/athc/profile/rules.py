"""Coaching-profile validation rules: dataclasses and TOML loader.

Rule data lives in external TOML files — none ship with this package. Use
`load_rules(paths, labels=...)` to load one or more into a `ProfileRules`. The
`allowed_*_categories` lists take the league's labels only. Rule semantics:
config/release/leagues/PNFL/profile.toml.
"""

from __future__ import annotations

import tomllib
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

from athc.errors import (
    TOML_NOT_UTF8,
    RulesFileError,
    dotted,
    invalid,
    invalid_section,
    reason_of,
    toml_reason,
    unknown_names,
)
from athc.fbpro98_play import (
    CategoryLabels,
    DefensiveCategory,
    OffensiveCategory,
    PlayCategory,
)
from athc.fbpro98_profile import Down, FieldPosition, MinutesRemaining, YardsToGo

# ---------------------------------------------------------------------------
# Play-category codes (.prf category byte values)
# ---------------------------------------------------------------------------

GOAL_LINE_RUN: Final = 0x00
RAZZLE_DAZZLE_RUN: Final = 0x01
RUN_LEFT: Final = 0x02
RUN_MIDDLE: Final = 0x03
RUN_RIGHT: Final = 0x04
GOAL_LINE_PASS: Final = 0x05
RAZZLE_DAZZLE_PASS: Final = 0x06
PASS_LONG_LEFT: Final = 0x07
PASS_LONG_MIDDLE: Final = 0x08
PASS_LONG_RIGHT: Final = 0x09
PASS_MEDIUM_LEFT: Final = 0x0A
PASS_MEDIUM_MIDDLE: Final = 0x0B
PASS_MEDIUM_RIGHT: Final = 0x0C
PASS_SHORT_LEFT: Final = 0x0D
PASS_SHORT_MIDDLE: Final = 0x0E
PASS_SHORT_RIGHT: Final = 0x0F
FIELD_GOAL_PAT: Final = 0x10
FAKE_FIELD_GOAL_RUN: Final = 0x11
FAKE_FIELD_GOAL_PASS: Final = 0x12
PUNT: Final = 0x13
FAKE_PUNT_RUN: Final = 0x14
FAKE_PUNT_PASS: Final = 0x15
RUN_CLOCK: Final = 0x16
RUN_RANDOM: Final = 0x17
PASS_LONG_RANDOM: Final = 0x18
PASS_MEDIUM_RANDOM: Final = 0x19
PASS_SHORT_RANDOM: Final = 0x1A

OFFENSE_CATEGORIES: Final[frozenset[int]] = frozenset(range(0x00, 0x1B))
DEFENSE_CATEGORIES: Final[frozenset[int]] = frozenset(range(0x00, 0x16))

# The categories the top-level allowed lists limit: all but the special ones
# (FG/PAT, the fakes, punt, run clock), which leagues give no labels.
OFFENSE_LIST_SCOPE: Final[frozenset[int]] = frozenset(range(0x00, 0x10)) | {
    RUN_RANDOM,
    PASS_LONG_RANDOM,
    PASS_MEDIUM_RANDOM,
    PASS_SHORT_RANDOM,
}
DEFENSE_LIST_SCOPE: Final[frozenset[int]] = frozenset(range(0x00, 0x10))

# Defense doesn't distinguish pass direction; the three direction codes share a
# single label.
PASS_LONG_ANY: Final[frozenset[int]] = frozenset(
    {PASS_LONG_LEFT, PASS_LONG_MIDDLE, PASS_LONG_RIGHT}
)
PASS_MEDIUM_ANY: Final[frozenset[int]] = frozenset(
    {PASS_MEDIUM_LEFT, PASS_MEDIUM_MIDDLE, PASS_MEDIUM_RIGHT}
)
PASS_SHORT_ANY: Final[frozenset[int]] = frozenset(
    {PASS_SHORT_LEFT, PASS_SHORT_MIDDLE, PASS_SHORT_RIGHT}
)


# ---------------------------------------------------------------------------
# Substitution position groups (prf spec section 2.2)
# ---------------------------------------------------------------------------

# Label -> (display name, side). The game exposes a side's own groups only; the
# other side's stay at the 80/90 default and aren't user-editable.
SUBSTITUTION_POSITIONS: Final[Mapping[str, tuple[str, str]]] = {
    "OL": ("Offensive linemen", "offense"),
    "QB": ("Quarterbacks", "offense"),
    "RB": ("Running backs", "offense"),
    "WR": ("Receivers", "offense"),
    "K": ("Kickers", "offense"),
    "DL": ("Defensive linemen", "defense"),
    "LB": ("Linebackers", "defense"),
    "DB": ("Defensive backs", "defense"),
}


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SituationRule:
    """One profile rule: game-state filters plus the constraints to apply where
    it matches. Each filter is `None` when omitted, meaning "any value of that
    bucket". PointSpread never filters. A situation gets every rule it matches.

    Constraints (each optional): `allowed_categories` limits which categories may
    have weight > 0; `disallowed_categories` are the categories that may not have
    weight, empty when the section has no `disallowed`; `mandatory_alternatives`
    holds one set per required category (at least one code in each must appear);
    `min_categories` raises the minimum distinct categories for matched
    situations.
    """

    time: MinutesRemaining | None
    down: Down | None
    yards: YardsToGo | None
    fields: frozenset[FieldPosition] | None
    allowed_categories: frozenset[int] | None
    disallowed_categories: frozenset[int]
    mandatory_alternatives: tuple[frozenset[int], ...]
    min_categories: int | None

    def matches(
        self,
        minutes: MinutesRemaining,
        down: Down,
        yards: YardsToGo,
        field_position: FieldPosition,
    ) -> bool:
        return (
            (self.time is None or self.time == minutes)
            and (self.down is None or self.down == down)
            and (self.yards is None or self.yards == yards)
            and (self.fields is None or field_position in self.fields)
        )


@dataclass(frozen=True, slots=True)
class PercentBound:
    """Constraint on one side (out or in) of a group's substitution pair: an exact
    value, or a range with either end optional. All None = that side is unchecked.
    """

    exact: int | None = None
    minimum: int | None = None
    maximum: int | None = None


@dataclass(frozen=True, slots=True)
class SubstitutionRule:
    """One position group's substitution constraints, one bound per side."""

    out_percent: PercentBound = PercentBound()
    in_percent: PercentBound = PercentBound()


@dataclass(frozen=True, slots=True)
class ProfileRules:
    """Coaching-profile validation rule set.

    `min_categories` is the baseline minimum distinct categories per situation
    (>= 0); a matching rule's `min_categories` raises it (the strictest wins).
    Omitted in the file, it defaults to 0 — no baseline, only rule-level apply.

    `audibles_allowed` omitted in the file defaults to True — no audibles check.

    `offense_allowed_categories` / `defense_allowed_categories` hold the codes
    a profile may use within the side's list scope (`OFFENSE_LIST_SCOPE`,
    `DEFENSE_LIST_SCOPE`); empty enforces nothing.

    The `[gameplan_compatibility]` flag gates the profile-vs-gameplan check
    `check-ppp` runs; it defaults False — not enforced.

    Every field is optional; an empty rule set enforces nothing.
    """

    audibles_allowed: bool = True
    substitutions: Mapping[str, SubstitutionRule] = field(default_factory=dict)
    offense_situations: tuple[SituationRule, ...] = ()
    defense_situations: tuple[SituationRule, ...] = ()
    min_categories: int = 0
    offense_allowed_categories: frozenset[int] = frozenset()
    defense_allowed_categories: frozenset[int] = frozenset()
    require_all_profile_categories_in_gameplan: bool = False


# ---------------------------------------------------------------------------
# TOML <-> code name maps
# ---------------------------------------------------------------------------

_DOWN_BY_NAME: Final[Mapping[str, Down]] = {
    "first": Down.FIRST,
    "second": Down.SECOND,
    "third": Down.THIRD,
    "fourth": Down.FOURTH,
}
_YARDS_BY_NAME: Final[Mapping[str, YardsToGo]] = {
    "0-1": YardsToGo.ZERO_TO_ONE,
    "2-5": YardsToGo.TWO_TO_FIVE,
    "6-10": YardsToGo.SIX_TO_TEN,
    ">10": YardsToGo.OVER_TEN,
}
_FIELD_BY_NAME: Final[Mapping[str, FieldPosition]] = {
    "inside_def_5": FieldPosition.INSIDE_DEF_5,
    "def_5_to_def_35": FieldPosition.DEF_5_TO_DEF_35,
    "def_35_to_off_35": FieldPosition.DEF_35_TO_OFF_35,
    "off_35_to_off_5": FieldPosition.OFF_35_TO_OFF_5,
    "inside_off_5": FieldPosition.INSIDE_OFF_5,
}
_TIME_BY_NAME: Final[Mapping[str, MinutesRemaining]] = {
    ">5:00": MinutesRemaining.OVER_FIVE,
    ">2:00-5:00": MinutesRemaining.TWO_TO_FIVE,
    ">1:00-2:00": MinutesRemaining.ONE_TO_TWO,
    ">0:15-1:00": MinutesRemaining.FIFTEEN_SEC_TO_ONE,
    "0:00-0:15": MinutesRemaining.ZERO_TO_FIFTEEN_SEC,
}
# Short labels for offense play categories — single code each.
_OFFENSE_CATEGORY_BY_NAME: Final[Mapping[str, frozenset[int]]] = {
    "GLR": frozenset({GOAL_LINE_RUN}),
    "RL":  frozenset({RUN_LEFT}),
    "RM":  frozenset({RUN_MIDDLE}),
    "RR":  frozenset({RUN_RIGHT}),
    "GLP": frozenset({GOAL_LINE_PASS}),
    "PRD": frozenset({RAZZLE_DAZZLE_PASS}),
    "PLR": frozenset({PASS_LONG_RIGHT}),
    "PML": frozenset({PASS_MEDIUM_LEFT}),
    "PMM": frozenset({PASS_MEDIUM_MIDDLE}),
    "PMR": frozenset({PASS_MEDIUM_RIGHT}),
    "PSL": frozenset({PASS_SHORT_LEFT}),
    "PSM": frozenset({PASS_SHORT_MIDDLE}),
    "PSR": frozenset({PASS_SHORT_RIGHT}),
}  # fmt: skip
# Defense names collapse the three pass directions to a single label.
_DEFENSE_CATEGORY_BY_NAME: Final[Mapping[str, frozenset[int]]] = {
    "GLrun":      frozenset({GOAL_LINE_RUN}),
    "RunDazzle":  frozenset({RAZZLE_DAZZLE_RUN}),
    "RunLeft":    frozenset({RUN_LEFT}),
    "RunMiddle":  frozenset({RUN_MIDDLE}),
    "RunRight":   frozenset({RUN_RIGHT}),
    "GLpass":     frozenset({GOAL_LINE_PASS}),
    "PassDazzle": frozenset({RAZZLE_DAZZLE_PASS}),
    "PassLong":   PASS_LONG_ANY,
    "PassMedium": PASS_MEDIUM_ANY,
    "PassShort":  PASS_SHORT_ANY,
}  # fmt: skip
# League category -> its .prf codes, for the top-level allowed lists. User
# Specific has no profile code, so its league label is not a list label.
_OFFENSE_CODES: Final[Mapping[OffensiveCategory, frozenset[int]]] = {
    OffensiveCategory.GOAL_LINE_RUN:      frozenset({GOAL_LINE_RUN}),
    OffensiveCategory.RAZZLE_DAZZLE_RUN:  frozenset({RAZZLE_DAZZLE_RUN}),
    OffensiveCategory.RUN_LEFT:           frozenset({RUN_LEFT}),
    OffensiveCategory.RUN_MIDDLE:         frozenset({RUN_MIDDLE}),
    OffensiveCategory.RUN_RIGHT:          frozenset({RUN_RIGHT}),
    OffensiveCategory.GOAL_LINE_PASS:     frozenset({GOAL_LINE_PASS}),
    OffensiveCategory.RAZZLE_DAZZLE_PASS: frozenset({RAZZLE_DAZZLE_PASS}),
    OffensiveCategory.PASS_LONG_LEFT:     frozenset({PASS_LONG_LEFT}),
    OffensiveCategory.PASS_LONG_MIDDLE:   frozenset({PASS_LONG_MIDDLE}),
    OffensiveCategory.PASS_LONG_RIGHT:    frozenset({PASS_LONG_RIGHT}),
    OffensiveCategory.PASS_MEDIUM_LEFT:   frozenset({PASS_MEDIUM_LEFT}),
    OffensiveCategory.PASS_MEDIUM_MIDDLE: frozenset({PASS_MEDIUM_MIDDLE}),
    OffensiveCategory.PASS_MEDIUM_RIGHT:  frozenset({PASS_MEDIUM_RIGHT}),
    OffensiveCategory.PASS_SHORT_LEFT:    frozenset({PASS_SHORT_LEFT}),
    OffensiveCategory.PASS_SHORT_MIDDLE:  frozenset({PASS_SHORT_MIDDLE}),
    OffensiveCategory.PASS_SHORT_RIGHT:   frozenset({PASS_SHORT_RIGHT}),
}  # fmt: skip
_DEFENSE_CODES: Final[Mapping[DefensiveCategory, frozenset[int]]] = {
    DefensiveCategory.GOAL_LINE_RUN:      frozenset({GOAL_LINE_RUN}),
    DefensiveCategory.RAZZLE_DAZZLE_RUN:  frozenset({RAZZLE_DAZZLE_RUN}),
    DefensiveCategory.RUN_LEFT:           frozenset({RUN_LEFT}),
    DefensiveCategory.RUN_MIDDLE:         frozenset({RUN_MIDDLE}),
    DefensiveCategory.RUN_RIGHT:          frozenset({RUN_RIGHT}),
    DefensiveCategory.GOAL_LINE_PASS:     frozenset({GOAL_LINE_PASS}),
    DefensiveCategory.RAZZLE_DAZZLE_PASS: frozenset({RAZZLE_DAZZLE_PASS}),
    DefensiveCategory.PASS_LONG:          PASS_LONG_ANY,
    DefensiveCategory.PASS_MEDIUM:        PASS_MEDIUM_ANY,
    DefensiveCategory.PASS_SHORT:         PASS_SHORT_ANY,
}  # fmt: skip

# Allowed keys at each nesting level. Any other key raises RulesFileError so
# typos like `[my_rule]` (missing `offense.`/`defense.` prefix) are caught early.
_ALLOWED_TOP_KEYS: Final[frozenset[str]] = frozenset(
    {
        "audibles_allowed",
        "min_categories",
        "gameplan_compatibility",
        "substitutions",
        "allowed_offensive_categories",
        "allowed_defensive_categories",
        "offense",
        "defense",
    }
)
# Compatibility checks run by `check-ppp`; each is a boolean.
_ALLOWED_COMPAT_KEYS: Final[frozenset[str]] = frozenset(
    {"require_all_profile_categories_in_gameplan"}
)
# Substitution group keys: per side, an exact value or min/max bounds.
_SUB_KEYS: Final[tuple[str, ...]] = tuple(
    f"{prefix}{side}_percent"
    for side in ("out", "in")
    for prefix in ("", "min_", "max_")
)
_ALLOWED_SUB_KEYS: Final[frozenset[str]] = frozenset(_SUB_KEYS)
_ALLOWED_SITUATION_KEYS: Final[frozenset[str]] = frozenset(
    {"time", "down", "yards", "fields", "allowed", "disallowed", "mandatory",
     "min_categories"}
)  # fmt: skip
_CONSTRAINT_KEYS: Final[frozenset[str]] = frozenset(
    {"allowed", "disallowed", "mandatory", "min_categories"}
)


# ---------------------------------------------------------------------------
# Loader
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _MergedData:
    """Mutable accumulator for merging multiple rules TOML files."""

    audibles_allowed: bool | None = None
    min_categories: int | None = None
    require_all_profile_categories_in_gameplan: bool | None = None
    substitutions: dict[str, SubstitutionRule] = field(default_factory=dict)
    offense_allowed: frozenset[int] | None = None
    defense_allowed: frozenset[int] | None = None
    # Keyed by section label so a later file's same-named rule replaces it.
    offense_rules: dict[str, SituationRule] = field(default_factory=dict)
    defense_rules: dict[str, SituationRule] = field(default_factory=dict)


def load_rules(paths: Iterable[Path | str], *, labels: CategoryLabels) -> ProfileRules:
    """Load one or more TOML rules files and merge into a `ProfileRules`.
    `labels` are the league's category labels.

    Files are merged in order. Top-level scalars, lists and
    `[gameplan_compatibility]` flags are overwritten by later files;
    `[substitutions]` merges per position group (a later file's same position
    replaces it); per-situation rules are replaced by section label.
    """
    path_list = [Path(p) for p in paths]
    if not path_list:
        raise RulesFileError("At least one rules file is required.")

    merged = _MergedData()
    errors: list[str] = []
    for path in path_list:
        try:
            data = _read_toml(path)
        except RulesFileError as e:
            errors.extend(e.errors)
            continue
        _merge_file(merged, data, errors, source=path, labels=labels)

    if errors:
        raise RulesFileError(errors)
    return _build_rules(merged)


def _read_toml(path: Path) -> Mapping[str, Any]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as e:
        raise RulesFileError(reason_of(e), path) from e
    except UnicodeDecodeError as e:
        raise RulesFileError(TOML_NOT_UTF8, path) from e
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise RulesFileError(toml_reason(e), path) from e


def _merge_file(
    merged: _MergedData,
    data: Mapping[str, Any],
    errors: list[str],
    *,
    source: Path,
    labels: CategoryLabels,
) -> None:
    """Apply one parsed TOML document onto `merged`, collecting every problem:
    each unknown name, then each bad value, each in file order."""
    names = _unknown_names(data)
    bad: list[str] = []
    for key, value in data.items():  # file order
        match key:
            case "audibles_allowed":
                if isinstance(value, bool):
                    merged.audibles_allowed = value
                else:
                    bad.append(invalid(key, value))
            case "min_categories":
                count = _count(value)
                if count is None:
                    bad.append(invalid(key, value))
                else:
                    merged.min_categories = count
            case "gameplan_compatibility":
                _merge_gameplan_compatibility(merged, value, bad)
            case "substitutions":
                _merge_substitutions(merged, value, bad)
            case "allowed_offensive_categories":
                by_label = _codes_by_label(labels.offense, _OFFENSE_CODES)
                codes = _expand_categories(value, by_label)
                if codes is None:
                    bad.append(invalid(key, value))
                else:
                    merged.offense_allowed = codes
            case "allowed_defensive_categories":
                by_label = _codes_by_label(labels.defense, _DEFENSE_CODES)
                codes = _expand_categories(value, by_label)
                if codes is None:
                    bad.append(invalid(key, value))
                else:
                    merged.defense_allowed = codes
            case "offense":
                merged.offense_rules.update(
                    _situation_rules(value, key, _OFFENSE_CATEGORY_BY_NAME, bad)
                )
            case "defense":
                merged.defense_rules.update(
                    _situation_rules(value, key, _DEFENSE_CATEGORY_BY_NAME, bad)
                )
    if names or bad:
        errors.extend(RulesFileError(names + bad, source).errors)


def _unknown_names(data: Mapping[str, Any]) -> list[str]:
    """Each unknown section and key of one rules file, in file order: a known
    section's own names where the section stands. Situation section names
    are the file's own, so any name goes."""
    out: list[str] = []
    for name, value in data.items():
        if name not in _ALLOWED_TOP_KEYS:
            out.extend(unknown_names({name: value}, ()))
        elif not isinstance(value, Mapping):
            continue
        elif name == "gameplan_compatibility":
            out.extend(unknown_names(value, _ALLOWED_COMPAT_KEYS, name))
        elif name == "substitutions":
            for position, group in value.items():
                if position not in SUBSTITUTION_POSITIONS:
                    out.extend(unknown_names({position: group}, (), name))
                elif isinstance(group, Mapping):
                    where = dotted(name, position)
                    out.extend(unknown_names(group, _ALLOWED_SUB_KEYS, where))
        elif name in ("offense", "defense"):
            for label, section in value.items():
                if isinstance(section, Mapping):
                    where = dotted(name, label)
                    out.extend(unknown_names(section, _ALLOWED_SITUATION_KEYS, where))
    return out


def _situation_rules(
    value: object,
    side: str,
    category_map: Mapping[str, frozenset[int]],
    problems: list[str],
) -> dict[str, SituationRule]:
    """The `[<side>.<label>]` situation rules of one document, by label. A
    `<side>` value or a label's value that is not a section goes to
    `problems`, and so does each bad rule."""
    if not isinstance(value, Mapping):
        problems.append(invalid(side, value))
        return {}
    rules: dict[str, SituationRule] = {}
    for label, section in value.items():
        if not isinstance(section, Mapping):
            problems.append(invalid(label, section, side))
            continue
        rule = _situation_rule(section, category_map, dotted(side, label), problems)
        if rule is not None:
            rules[label] = rule
    return rules


def _situation_rule(
    section: Mapping[str, Any],
    category_map: Mapping[str, frozenset[int]],
    name: str,
    problems: list[str],
) -> SituationRule | None:
    """One situation section as a rule. It needs a constraint and takes at
    most one of `allowed` / `disallowed`, else the section is invalid; each
    bad value goes to `problems`. None when the section has any problem."""
    count = len(problems)
    present = set(section) & _CONSTRAINT_KEYS
    if not present or {"allowed", "disallowed"} <= present:
        problems.append(invalid_section(name))
    parsers: Mapping[str, Callable[[object], object | None]] = {
        "time": lambda v: _lookup(v, _TIME_BY_NAME),
        "down": lambda v: _lookup(v, _DOWN_BY_NAME),
        "yards": lambda v: _lookup(v, _YARDS_BY_NAME),
        "fields": _fields,
        "allowed": lambda v: _expand_categories(v, category_map),
        "disallowed": lambda v: _expand_categories(v, category_map),
        "mandatory": lambda v: _mandatory(v, category_map),
        "min_categories": _count,
    }
    values: dict[str, Any] = {}
    for key, value in section.items():  # file order
        parse = parsers.get(key)
        if parse is None:
            continue
        parsed = parse(value)
        if parsed is None:
            problems.append(invalid(key, value, name))
        else:
            values[key] = parsed
    if len(problems) != count:
        return None
    return SituationRule(
        time=values.get("time"),
        down=values.get("down"),
        yards=values.get("yards"),
        fields=values.get("fields"),
        allowed_categories=values.get("allowed"),
        disallowed_categories=values.get("disallowed", frozenset()),
        mandatory_alternatives=values.get("mandatory", ()),
        min_categories=values.get("min_categories"),
    )


def _expand_categories(
    names: object, category_map: Mapping[str, frozenset[int]]
) -> frozenset[int] | None:
    """The codes of a list of category names; None when it is not one."""
    if not isinstance(names, list):
        return None
    codes: set[int] = set()
    for name in names:
        if not isinstance(name, str) or name not in category_map:
            return None
        codes.update(category_map[name])
    return frozenset(codes)


def _mandatory(
    names: object, category_map: Mapping[str, frozenset[int]]
) -> tuple[frozenset[int], ...] | None:
    # Flat list: every category listed must be used. One name per entry; a name
    # that covers several codes (e.g. defensive PassShort) is met by any.
    if not isinstance(names, list):
        return None
    out: list[frozenset[int]] = []
    for name in names:
        codes = _expand_categories([name], category_map)
        if codes is None:
            return None
        out.append(codes)
    return tuple(out)


def _codes_by_label[C: PlayCategory](
    labels: Mapping[C, str], codes: Mapping[C, frozenset[int]]
) -> dict[str, frozenset[int]]:
    """The league's label -> codes, for each labeled category that has codes.
    Only league labels count in the top-level allowed lists — never a game
    name."""
    return {label: codes[c] for c, label in labels.items() if c in codes}


def _merge_gameplan_compatibility(
    merged: _MergedData, value: object, problems: list[str]
) -> None:
    """Parse `[gameplan_compatibility]`: one boolean per compatibility check;
    each bad value goes to `problems`."""
    section = "gameplan_compatibility"
    if not isinstance(value, Mapping):
        problems.append(invalid(section, value))
        return
    for key, flag in value.items():
        if key not in _ALLOWED_COMPAT_KEYS:
            continue
        if isinstance(flag, bool):
            setattr(merged, key, flag)
        else:
            problems.append(invalid(key, flag, section))


def _merge_substitutions(
    merged: _MergedData, value: object, problems: list[str]
) -> None:
    """Parse `[substitutions]`: one position label -> per-side bounds. Each
    problem goes to `problems`; a later file's same position replaces it."""
    section = "substitutions"
    if not isinstance(value, Mapping):
        problems.append(invalid(section, value))
        return
    for position, group in value.items():
        if position not in SUBSTITUTION_POSITIONS:
            continue
        if not isinstance(group, Mapping):
            problems.append(invalid(position, group, section))
            continue
        rule = _substitution_rule(group, dotted(section, position), problems)
        if rule is not None:
            merged.substitutions[position] = rule


def _substitution_rule(
    group: Mapping[str, Any], name: str, problems: list[str]
) -> SubstitutionRule | None:
    """One position group's bounds. A group with no key, an exact value beside
    a bound on one side, a minimum above its maximum, or an exact out above
    the exact in makes the section invalid; each bad value goes to
    `problems`. None when the group has any problem."""
    count = len(problems)
    percents: dict[str, int] = {}
    for key, value in group.items():  # file order
        if key not in _ALLOWED_SUB_KEYS:
            continue
        percent = _percent(value)
        if percent is None:
            problems.append(invalid(key, value, name))
        else:
            percents[key] = percent
    out = _percent_bound(percents, "out")
    in_ = _percent_bound(percents, "in")
    # The game requires out <= in; only the two exact values are compared.
    out_above_in = (
        out is not None
        and in_ is not None
        and out.exact is not None
        and in_.exact is not None
        and out.exact > in_.exact
    )
    if not group or out is None or in_ is None or out_above_in:
        problems.insert(count, invalid_section(name))
    if len(problems) != count or out is None or in_ is None:
        return None
    return SubstitutionRule(out_percent=out, in_percent=in_)


def _percent_bound(percents: Mapping[str, int], side: str) -> PercentBound | None:
    """One side's keys: `<side>_percent` (exact) or `min_/max_<side>_percent`.
    None when the exact value comes with a bound, or the minimum is above the
    maximum."""
    exact = percents.get(f"{side}_percent")
    minimum = percents.get(f"min_{side}_percent")
    maximum = percents.get(f"max_{side}_percent")
    if exact is not None and (minimum is not None or maximum is not None):
        return None
    if minimum is not None and maximum is not None and minimum > maximum:
        return None
    return PercentBound(exact=exact, minimum=minimum, maximum=maximum)


def _lookup[T](value: object, name_map: Mapping[str, T]) -> T | None:
    """A single bucket filter by its name; None when it names none."""
    return name_map.get(value) if isinstance(value, str) else None


def _fields(value: object) -> frozenset[FieldPosition] | None:
    """`fields` filter: a non-empty list of field-position names."""
    if not isinstance(value, list) or not value:
        return None
    out: set[FieldPosition] = set()
    for name in value:
        position = _lookup(name, _FIELD_BY_NAME)
        if position is None:
            return None
        out.add(position)
    return frozenset(out)


def _whole(value: object) -> int | None:
    # TOML's true and false are not numbers here, though Python's bool is an int.
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _count(value: object) -> int | None:
    """A count, 0 or more."""
    n = _whole(value)
    return n if n is not None and n >= 0 else None


def _percent(value: object) -> int | None:
    """A whole-number percent, 0 to 100."""
    n = _whole(value)
    return n if n is not None and 0 <= n <= 100 else None


def _build_rules(m: _MergedData) -> ProfileRules:
    # Omitted scalars fall back to the ProfileRules defaults (audibles_allowed
    # True = no check; min_categories 0 = no baseline).
    scalars: dict[str, Any] = {}
    if m.audibles_allowed is not None:
        scalars["audibles_allowed"] = m.audibles_allowed
    if m.min_categories is not None:
        scalars["min_categories"] = m.min_categories
    if m.require_all_profile_categories_in_gameplan is not None:
        scalars["require_all_profile_categories_in_gameplan"] = (
            m.require_all_profile_categories_in_gameplan
        )
    return ProfileRules(
        substitutions=dict(m.substitutions),
        offense_situations=tuple(m.offense_rules.values()),
        defense_situations=tuple(m.defense_rules.values()),
        offense_allowed_categories=m.offense_allowed or frozenset(),
        defense_allowed_categories=m.defense_allowed or frozenset(),
        **scalars,
    )


__all__ = [
    "DEFENSE_CATEGORIES",
    "DEFENSE_LIST_SCOPE",
    "OFFENSE_CATEGORIES",
    "OFFENSE_LIST_SCOPE",
    "PASS_LONG_ANY",
    "PASS_MEDIUM_ANY",
    "PASS_SHORT_ANY",
    "SUBSTITUTION_POSITIONS",
    "PercentBound",
    "ProfileRules",
    "RulesFileError",
    "SituationRule",
    "SubstitutionRule",
    "load_rules",
]
