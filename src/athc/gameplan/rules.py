"""Gameplan validation rules and their TOML loader.

No rules ship with the package. `load_rules(paths, labels=...)` parses one or
more external TOML files into a `Rules` value; later files layer over earlier
ones (per-category replace, scalar overwrite). Categories are keyed by the
league's label from league.toml (`[offense.PSL]`, `[defense.RunDazzle]`); a
category the league does not label uses its game name, quoted
(`[offense."Pass Long Left"]`). The `allowed_*_categories` lists take the
league's labels only.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from fractions import Fraction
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
from athc.fbpro98_gameplan import GamePlan
from athc.fbpro98_play import (
    CategoryLabels,
    DefensiveCategory,
    OffensiveCategory,
    SpecialOffensiveCategory,
)


@dataclass(frozen=True, slots=True)
class OffenseCategoryRule:
    """Constraints on one offensive game category. Every field is optional.

    `required` (default False) True means the category must appear with at least
    `min_count` plays; False is optional but still enforces the caps if used.
    `min_count` defaults to 0. `max_count` caps the play count when set.

    Attribute caps apply only when set: `qb_runs` for run categories, `rollouts`
    and `timed` for pass categories. Each comes in three forms and a rules file
    may set at most one per attribute — `_count` (>= 0 plays), `_ratio` (a
    `Fraction` in [0, 1]) or `_percent` (a whole number 0-100).
    """

    required: bool = False
    min_count: int = 0
    max_count: int | None = None
    max_qb_runs_count: int | None = None
    max_qb_runs_ratio: Fraction | None = None
    max_qb_runs_percent: int | None = None
    max_rollouts_count: int | None = None
    max_rollouts_ratio: Fraction | None = None
    max_rollouts_percent: int | None = None
    max_timed_count: int | None = None
    max_timed_ratio: Fraction | None = None
    max_timed_percent: int | None = None


@dataclass(frozen=True, slots=True)
class DefenseCategoryRule:
    """Constraints on one defensive game category. Every field is optional:
    `required` defaults False, `min_count` 0. `max_count` caps the play count.

    `two_dl` caps plays using the 2-DL (Run-and-Shoot) defensive front, in the
    same three mutually exclusive forms as the offense caps."""

    required: bool = False
    min_count: int = 0
    max_count: int | None = None
    max_two_dl_count: int | None = None
    max_two_dl_ratio: Fraction | None = None
    max_two_dl_percent: int | None = None


@dataclass(frozen=True, slots=True)
class Rules:
    """A gameplan validation rule set, loaded from external TOML. Every field is
    optional; an empty rule set enforces nothing.

    `allowed_offensive_categories` / `allowed_defensive_categories` hold the
    game names of the categories a gameplan may contain; empty allows every
    category.

    The `[profile_compatibility]` flag gates the gameplan-vs-profile check
    `check-ppp` runs; it defaults False — not enforced.
    """

    offense_categories: Mapping[str, OffenseCategoryRule] = field(default_factory=dict)
    defense_categories: Mapping[str, DefenseCategoryRule] = field(default_factory=dict)
    required_special_categories: frozenset[int] = frozenset()
    allowed_offensive_categories: frozenset[str] = frozenset()
    allowed_defensive_categories: frozenset[str] = frozenset()
    custom_special_play_required: bool = False
    require_all_gameplan_categories_in_profile: bool = False


@dataclass(frozen=True, slots=True)
class _SectionLabels:
    """[offense.X] / [defense.X] section labels for one league: each category's
    league label, else its game name."""

    offense: Mapping[str, OffensiveCategory]
    defense: Mapping[str, DefensiveCategory]

    @classmethod
    def from_labels(cls, labels: CategoryLabels) -> _SectionLabels:
        return cls(
            {labels.label(c): c for c in OffensiveCategory},
            {labels.label(c): c for c in DefensiveCategory},
        )


# Special-category name -> code byte. Every game plan already holds a stock play
# in each special category, so a required one needs a custom play; the clock
# categories have no custom slot and can't be required.
_SPECIAL_CATEGORY_BY_NAME: Final[Mapping[str, int]] = {
    c.long: c.code
    for c in SpecialOffensiveCategory
    if c.code in GamePlan.CUSTOM_SPECIAL_CATEGORIES
}

# Each capped attribute takes exactly one of these three mutually exclusive forms.
_CAP_FORMS: Final[tuple[str, ...]] = ("count", "ratio", "percent")
# A ratio is written n/m only; the sign lets a negative one fail on its range.
_RATIO_FORM: Final[re.Pattern[str]] = re.compile(r"-?\d+/\d+")

_RUN_ATTRS: Final[tuple[str, ...]] = ("qb_runs",)
_PASS_ATTRS: Final[tuple[str, ...]] = ("rollouts", "timed")
_DEFENSE_ATTRS: Final[tuple[str, ...]] = ("two_dl",)


def _subkeys(attrs: tuple[str, ...]) -> frozenset[str]:
    return frozenset({"required", "min_count", "max_count"}) | {
        f"max_{attr}_{form}" for attr in attrs for form in _CAP_FORMS
    }


_RUN_SUBKEYS: Final[frozenset[str]] = _subkeys(_RUN_ATTRS)
_PASS_SUBKEYS: Final[frozenset[str]] = _subkeys(_PASS_ATTRS)
_DEFENSE_SUBKEYS: Final[frozenset[str]] = _subkeys(_DEFENSE_ATTRS)
_ALLOWED_TOP_KEYS: Final[frozenset[str]] = frozenset(
    {
        "required_special_categories",
        "custom_special_play_required",
        "allowed_offensive_categories",
        "allowed_defensive_categories",
        "profile_compatibility",
        "offense",
        "defense",
    }
)
# Compatibility checks run by `check-ppp`; each is a boolean.
_ALLOWED_COMPAT_KEYS: Final[frozenset[str]] = frozenset(
    {"require_all_gameplan_categories_in_profile"}
)


@dataclass(slots=True)
class _MergedData:
    required_special_categories: frozenset[int] | None = None
    custom_special_play_required: bool | None = None
    allowed_offensive: frozenset[str] | None = None
    allowed_defensive: frozenset[str] | None = None
    require_all_gameplan_categories_in_profile: bool | None = None
    offense: dict[str, OffenseCategoryRule] = field(default_factory=dict)
    defense: dict[str, DefenseCategoryRule] = field(default_factory=dict)


def load_rules(paths: Iterable[Path | str], *, labels: CategoryLabels) -> Rules:
    """Load one or more TOML rules files and merge them into a `Rules`. `labels`
    are the league's category labels, the section names a file may use.

    Files merge in order: top-level scalars/lists overwrite; per-category rules
    overwrite per category key.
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
    sections = _SectionLabels.from_labels(labels)
    names = _unknown_names(data, sections)
    bad: list[str] = []
    for key, value in data.items():  # file order
        match key:
            case "required_special_categories":
                codes = _map_each(value, _SPECIAL_CATEGORY_BY_NAME)
                if codes is None:
                    bad.append(invalid(key, value))
                else:
                    merged.required_special_categories = frozenset(codes)
            case "custom_special_play_required":
                if isinstance(value, bool):
                    merged.custom_special_play_required = value
                else:
                    bad.append(invalid(key, value))
            case "allowed_offensive_categories":
                allowed = _category_label_set(value, labels.offense)
                if allowed is None:
                    bad.append(invalid(key, value))
                else:
                    merged.allowed_offensive = allowed
            case "allowed_defensive_categories":
                allowed = _category_label_set(value, labels.defense)
                if allowed is None:
                    bad.append(invalid(key, value))
                else:
                    merged.allowed_defensive = allowed
            case "profile_compatibility":
                _merge_profile_compatibility(merged, value, bad)
            case "offense":
                merged.offense.update(
                    _side_rules(value, key, sections.offense, _offense_rule, bad)
                )
            case "defense":
                merged.defense.update(
                    _side_rules(value, key, sections.defense, _defense_rule, bad)
                )
    if names or bad:
        errors.extend(RulesFileError(names + bad, source).errors)


def _unknown_names(data: Mapping[str, Any], sections: _SectionLabels) -> list[str]:
    """Each unknown section and key of one rules file, in file order: a known
    section's own names where the section stands. A category section the
    league has no label for is an unknown section."""
    out: list[str] = []
    for name, value in data.items():
        if name not in _ALLOWED_TOP_KEYS:
            out.extend(unknown_names({name: value}, ()))
        elif name == "profile_compatibility" and isinstance(value, Mapping):
            out.extend(unknown_names(value, _ALLOWED_COMPAT_KEYS, name))
        elif name in ("offense", "defense") and isinstance(value, Mapping):
            by_label = sections.offense if name == "offense" else sections.defense
            for label, section in value.items():
                member = by_label.get(label)
                if member is None:
                    out.extend(unknown_names({label: section}, (), name))
                elif isinstance(section, Mapping):
                    known = _known_rule_keys(member)
                    out.extend(unknown_names(section, known, dotted(name, label)))
    return out


def _known_rule_keys(member: OffensiveCategory | DefensiveCategory) -> frozenset[str]:
    if isinstance(member, DefensiveCategory):
        return _DEFENSE_SUBKEYS
    return _RUN_SUBKEYS if member.is_run else _PASS_SUBKEYS


def _merge_profile_compatibility(
    merged: _MergedData, value: object, problems: list[str]
) -> None:
    """Parse `[profile_compatibility]`: one boolean per compatibility check;
    each bad value goes to `problems`."""
    section = "profile_compatibility"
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


def _side_rules[M: OffensiveCategory | DefensiveCategory, R](
    value: object,
    side: str,
    by_label: Mapping[str, M],
    build: Callable[[M, Mapping[str, Any], str, list[str]], R | None],
    problems: list[str],
) -> dict[str, R]:
    """The `[<side>.<label>]` rules of one document, by game name. A `<side>`
    value or a label's value that is not a section goes to `problems`, and so
    does each bad rule; unknown labels are left out."""
    if not isinstance(value, Mapping):
        problems.append(invalid(side, value))
        return {}
    rules: dict[str, R] = {}
    for label, section in value.items():
        member = by_label.get(label)
        if member is None:
            continue
        if not isinstance(section, Mapping):
            problems.append(invalid(label, section, side))
            continue
        rule = build(member, section, dotted(side, label), problems)
        if rule is not None:
            rules[member.long] = rule
    return rules


def _offense_rule(
    member: OffensiveCategory,
    section: Mapping[str, Any],
    name: str,
    problems: list[str],
) -> OffenseCategoryRule | None:
    attrs = _RUN_ATTRS if member.is_run else _PASS_ATTRS
    fields = _rule_fields(section, attrs, _known_rule_keys(member), name, problems)
    return None if fields is None else OffenseCategoryRule(**fields)


def _defense_rule(
    member: DefensiveCategory,
    section: Mapping[str, Any],
    name: str,
    problems: list[str],
) -> DefenseCategoryRule | None:
    fields = _rule_fields(section, _DEFENSE_ATTRS, _DEFENSE_SUBKEYS, name, problems)
    return None if fields is None else DefenseCategoryRule(**fields)


def _rule_fields(
    section: Mapping[str, Any],
    attrs: tuple[str, ...],
    known: frozenset[str],
    name: str,
    problems: list[str],
) -> dict[str, Any] | None:
    """One rule section's fields, by key. An empty section, or two cap forms
    of one attribute, makes the section invalid; each bad value goes to
    `problems`. None when the section has any problem."""
    count = len(problems)
    if not section or any(_forms_given(section, attr) > 1 for attr in attrs):
        problems.append(invalid_section(name))
    fields: dict[str, Any] = {}
    for key, value in section.items():  # file order
        if key not in known:
            continue
        parsed = _parser(key)(value)
        if parsed is None:
            problems.append(invalid(key, value, name))
        else:
            fields[key] = parsed
    return fields if len(problems) == count else None


def _forms_given(section: Mapping[str, Any], attr: str) -> int:
    """How many cap forms of `attr` the section sets; it takes one at most."""
    return sum(f"max_{attr}_{form}" in section for form in _CAP_FORMS)


def _parser(key: str) -> Callable[[object], object | None]:
    """The parser for a rule key's value: the value it gives, or None when
    the value is bad."""
    if key == "required":
        return _flag
    if key.endswith("_ratio"):
        return _fraction
    if key.endswith("_percent"):
        return _percent
    return _count  # min_count, max_count, max_<attr>_count


def _build_rules(m: _MergedData) -> Rules:
    return Rules(
        offense_categories=dict(m.offense),
        defense_categories=dict(m.defense),
        required_special_categories=m.required_special_categories or frozenset(),
        allowed_offensive_categories=m.allowed_offensive or frozenset(),
        allowed_defensive_categories=m.allowed_defensive or frozenset(),
        custom_special_play_required=bool(m.custom_special_play_required),
        require_all_gameplan_categories_in_profile=bool(
            m.require_all_gameplan_categories_in_profile
        ),
    )


def _flag(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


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


def _fraction(value: object) -> Fraction | None:
    """`"n/m"` as a Fraction from 0 to 1."""
    if not isinstance(value, str) or not _RATIO_FORM.fullmatch(value):
        return None
    try:
        fraction = Fraction(value)
    except (ValueError, ZeroDivisionError):
        return None
    return fraction if 0 <= fraction <= 1 else None


def _category_label_set(
    value: object,
    table: Mapping[OffensiveCategory, str] | Mapping[DefensiveCategory, str],
) -> frozenset[str] | None:
    """A list of the league's labels for one side -> the categories' game names;
    None when it is not one. Only league labels count — the list never needs a
    category the league has no label for."""
    by_label = {label: category.long for category, label in table.items()}
    return _map_each(value, by_label)


def _map_each[T](names: object, name_map: Mapping[str, T]) -> frozenset[T] | None:
    """Each name of the list `names` mapped; None when `names` is not a list
    of names `name_map` holds."""
    if not isinstance(names, list):
        return None
    out: set[T] = set()
    for name in names:
        if not isinstance(name, str) or name not in name_map:
            return None
        out.add(name_map[name])
    return frozenset(out)


__all__ = [
    "DefenseCategoryRule",
    "OffenseCategoryRule",
    "Rules",
    "RulesFileError",
    "load_rules",
]
