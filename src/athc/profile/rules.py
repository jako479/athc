"""Coaching-profile validation rules: dataclasses and TOML loader.

Rule data lives in external TOML files — none ship with this package. Use
`load_rules(paths, labels=...)` to load one or more into a `ProfileRules`. The
`allowed_*_categories` lists take the league's labels for the run and pass
categories and the game's names for the special ones. Rule semantics:
config/release/leagues/PNFL/profile.toml.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

from athc import tomlfile
from athc.errors import (
    RulesFileError,
    dotted,
    invalid,
    invalid_section,
    unknown_names,
)
from athc.fbpro98_play import (
    CategoryLabels,
    DefensiveCategory,
    OffensiveCategory,
    PlayCategory,
)
from athc.fbpro98_profile import (
    DEFENSE_CATEGORIES,
    Down,
    FieldPosition,
    MinutesRemaining,
    ProfileCategory,
    ProfileType,
    YardsToGo,
)
from athc.profile.display import category_name
from athc.rulesfile import merge_rules_files

_C = ProfileCategory

# ---------------------------------------------------------------------------
# Substitution position groups (prf spec section 2.2)
# ---------------------------------------------------------------------------

# Label -> (display name, side). A profile uses only its own side's groups.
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
    holds one set per required category (at least one category in each must
    appear);
    `min_categories` raises the minimum distinct categories for matched
    situations.
    """

    time: MinutesRemaining | None
    down: Down | None
    yards: YardsToGo | None
    fields: frozenset[FieldPosition] | None
    allowed_categories: frozenset[ProfileCategory] | None
    disallowed_categories: frozenset[ProfileCategory]
    mandatory_alternatives: tuple[frozenset[ProfileCategory], ...]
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

    `offense_allowed_categories` / `defense_allowed_categories` are the
    league's whitelists: every category a profile of that side may use, in a
    situation or a PAT. A category the list leaves out is banned; empty
    enforces nothing.

    The `[gameplan_compatibility]` flag gates the profile-vs-gameplan check
    `check-ppp` runs; it defaults False — not enforced.

    Every field is optional; an empty rule set enforces nothing.
    """

    audibles_allowed: bool = True
    substitutions: Mapping[str, SubstitutionRule] = field(default_factory=dict)
    offense_situations: tuple[SituationRule, ...] = ()
    defense_situations: tuple[SituationRule, ...] = ()
    min_categories: int = 0
    offense_allowed_categories: frozenset[ProfileCategory] = frozenset()
    defense_allowed_categories: frozenset[ProfileCategory] = frozenset()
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
# Short labels for offense play categories in a situation section.
_OFFENSE_CATEGORY_BY_NAME: Final[Mapping[str, ProfileCategory]] = {
    "GLR": _C.GOAL_LINE_RUN,
    "RL":  _C.RUN_LEFT,
    "RM":  _C.RUN_MIDDLE,
    "RR":  _C.RUN_RIGHT,
    "GLP": _C.GOAL_LINE_PASS,
    "PRD": _C.RAZZLE_DAZZLE_PASS,
    "PLR": _C.PASS_LONG_RIGHT,
    "PML": _C.PASS_MEDIUM_LEFT,
    "PMM": _C.PASS_MEDIUM_MIDDLE,
    "PMR": _C.PASS_MEDIUM_RIGHT,
    "PSL": _C.PASS_SHORT_LEFT,
    "PSM": _C.PASS_SHORT_MIDDLE,
    "PSR": _C.PASS_SHORT_RIGHT,
}  # fmt: skip
# A defensive pass has no direction: each depth is its Left category.
_DEFENSE_CATEGORY_BY_NAME: Final[Mapping[str, ProfileCategory]] = {
    "GLrun":      _C.GOAL_LINE_RUN,
    "RunDazzle":  _C.RAZZLE_DAZZLE_RUN,
    "RunLeft":    _C.RUN_LEFT,
    "RunMiddle":  _C.RUN_MIDDLE,
    "RunRight":   _C.RUN_RIGHT,
    "GLpass":     _C.GOAL_LINE_PASS,
    "PassDazzle": _C.RAZZLE_DAZZLE_PASS,
    "PassLong":   _C.PASS_LONG_LEFT,
    "PassMedium": _C.PASS_MEDIUM_LEFT,
    "PassShort":  _C.PASS_SHORT_LEFT,
}  # fmt: skip
# League category -> its .prf category, for the top-level allowed lists. User
# Specific has no profile category, so its league label is not a list label.
_OFFENSE_PROFILE_CATEGORIES: Final[Mapping[OffensiveCategory, ProfileCategory]] = {
    OffensiveCategory.GOAL_LINE_RUN:      _C.GOAL_LINE_RUN,
    OffensiveCategory.RAZZLE_DAZZLE_RUN:  _C.RAZZLE_DAZZLE_RUN,
    OffensiveCategory.RUN_LEFT:           _C.RUN_LEFT,
    OffensiveCategory.RUN_MIDDLE:         _C.RUN_MIDDLE,
    OffensiveCategory.RUN_RIGHT:          _C.RUN_RIGHT,
    OffensiveCategory.GOAL_LINE_PASS:     _C.GOAL_LINE_PASS,
    OffensiveCategory.RAZZLE_DAZZLE_PASS: _C.RAZZLE_DAZZLE_PASS,
    OffensiveCategory.PASS_LONG_LEFT:     _C.PASS_LONG_LEFT,
    OffensiveCategory.PASS_LONG_MIDDLE:   _C.PASS_LONG_MIDDLE,
    OffensiveCategory.PASS_LONG_RIGHT:    _C.PASS_LONG_RIGHT,
    OffensiveCategory.PASS_MEDIUM_LEFT:   _C.PASS_MEDIUM_LEFT,
    OffensiveCategory.PASS_MEDIUM_MIDDLE: _C.PASS_MEDIUM_MIDDLE,
    OffensiveCategory.PASS_MEDIUM_RIGHT:  _C.PASS_MEDIUM_RIGHT,
    OffensiveCategory.PASS_SHORT_LEFT:    _C.PASS_SHORT_LEFT,
    OffensiveCategory.PASS_SHORT_MIDDLE:  _C.PASS_SHORT_MIDDLE,
    OffensiveCategory.PASS_SHORT_RIGHT:   _C.PASS_SHORT_RIGHT,
}  # fmt: skip
_DEFENSE_PROFILE_CATEGORIES: Final[Mapping[DefensiveCategory, ProfileCategory]] = {
    DefensiveCategory.GOAL_LINE_RUN:      _C.GOAL_LINE_RUN,
    DefensiveCategory.RAZZLE_DAZZLE_RUN:  _C.RAZZLE_DAZZLE_RUN,
    DefensiveCategory.RUN_LEFT:           _C.RUN_LEFT,
    DefensiveCategory.RUN_MIDDLE:         _C.RUN_MIDDLE,
    DefensiveCategory.RUN_RIGHT:          _C.RUN_RIGHT,
    DefensiveCategory.GOAL_LINE_PASS:     _C.GOAL_LINE_PASS,
    DefensiveCategory.RAZZLE_DAZZLE_PASS: _C.RAZZLE_DAZZLE_PASS,
    DefensiveCategory.PASS_LONG:          _C.PASS_LONG_LEFT,
    DefensiveCategory.PASS_MEDIUM:        _C.PASS_MEDIUM_LEFT,
    DefensiveCategory.PASS_SHORT:         _C.PASS_SHORT_LEFT,
}  # fmt: skip
# The special categories, which leagues give no labels: a top-level allowed
# list names them as the game does. Defense has no Run Clock. The random
# categories have neither a label nor a place in a list, so a list bans them.
_SPECIAL_CATEGORIES: Final = (
    _C.FIELD_GOAL_PAT,
    _C.FAKE_FIELD_GOAL_RUN,
    _C.FAKE_FIELD_GOAL_PASS,
    _C.PUNT,
    _C.FAKE_PUNT_RUN,
    _C.FAKE_PUNT_PASS,
    _C.RUN_CLOCK,
)
_OFFENSE_SPECIAL_BY_NAME: Final[Mapping[str, ProfileCategory]] = {
    category_name(category, ProfileType.OFFENSE): category
    for category in _SPECIAL_CATEGORIES
}
_DEFENSE_SPECIAL_BY_NAME: Final[Mapping[str, ProfileCategory]] = {
    name: category
    for name, category in _OFFENSE_SPECIAL_BY_NAME.items()
    if category in DEFENSE_CATEGORIES
}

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
    offense_allowed: frozenset[ProfileCategory] | None = None
    defense_allowed: frozenset[ProfileCategory] | None = None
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
    merged = _MergedData()

    def merge(data: Mapping[str, Any], errors: list[str], source: Path) -> None:
        _merge_file(merged, data, errors, source=source, labels=labels)

    merge_rules_files(paths, merge)
    return _build_rules(merged)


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
                count = tomlfile.count(value)
                if count is None:
                    bad.append(invalid(key, value))
                else:
                    merged.min_categories = count
            case "gameplan_compatibility":
                _merge_gameplan_compatibility(merged, value, bad)
            case "substitutions":
                _merge_substitutions(merged, value, bad)
            case "allowed_offensive_categories":
                by_label = _categories_by_label(
                    labels.offense,
                    _OFFENSE_PROFILE_CATEGORIES,
                    _OFFENSE_SPECIAL_BY_NAME,
                )
                categories = _expand_categories(value, by_label)
                if categories is None:
                    bad.append(invalid(key, value))
                else:
                    merged.offense_allowed = categories
            case "allowed_defensive_categories":
                by_label = _categories_by_label(
                    labels.defense,
                    _DEFENSE_PROFILE_CATEGORIES,
                    _DEFENSE_SPECIAL_BY_NAME,
                )
                categories = _expand_categories(value, by_label)
                if categories is None:
                    bad.append(invalid(key, value))
                else:
                    merged.defense_allowed = categories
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
    category_map: Mapping[str, ProfileCategory],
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
    category_map: Mapping[str, ProfileCategory],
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
        "min_categories": tomlfile.count,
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
    names: object, category_map: Mapping[str, ProfileCategory]
) -> frozenset[ProfileCategory] | None:
    """The categories of a list of category names; None when it is not one."""
    if not isinstance(names, list):
        return None
    categories: set[ProfileCategory] = set()
    for name in names:
        if not isinstance(name, str) or name not in category_map:
            return None
        categories.add(category_map[name])
    return frozenset(categories)


def _mandatory(
    names: object, category_map: Mapping[str, ProfileCategory]
) -> tuple[frozenset[ProfileCategory], ...] | None:
    # Flat list: every category listed must be used, one name per entry.
    if not isinstance(names, list):
        return None
    out: list[frozenset[ProfileCategory]] = []
    for name in names:
        categories = _expand_categories([name], category_map)
        if categories is None:
            return None
        out.append(categories)
    return tuple(out)


def _categories_by_label[C: PlayCategory](
    labels: Mapping[C, str],
    profile_categories: Mapping[C, ProfileCategory],
    special_by_name: Mapping[str, ProfileCategory],
) -> dict[str, ProfileCategory]:
    """The names a top-level allowed list takes -> profile category: the
    league's label for each labeled run or pass category (never its game
    name), and the game's name for each special category."""
    by_label = dict(special_by_name)
    by_label.update(
        (label, profile_categories[c])
        for c, label in labels.items()
        if c in profile_categories
    )
    return by_label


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
        percent = tomlfile.percent(value)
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
    "SUBSTITUTION_POSITIONS",
    "PercentBound",
    "ProfileRules",
    "RulesFileError",
    "SituationRule",
    "SubstitutionRule",
    "load_rules",
]
