"""Unit tests for the gameplan rules loader."""

from __future__ import annotations

from fractions import Fraction
from functools import partial
from pathlib import Path

import pytest

from athc.errors import FILE_NOT_FOUND
from athc.fbpro98_play import CategoryLabels
from athc.gameplan import DefenseCategoryRule, OffenseCategoryRule, Rules
from athc.gameplan import load_rules as _load_rules
from athc.gameplan.rules import RulesFileError
from tests.conftest import (
    PNFL_LABELS,
    league_labels,
    shipped_files,
    shipped_id,
    toml_error,
)

# Every test loads with the PNFL labels unless it says otherwise.
load_rules = partial(_load_rules, labels=PNFL_LABELS)

OFF_SECTION = """
[offense.RM]
required = true
min_count = 10
"""


def write(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "rules.toml"
    p.write_text(text, encoding="utf-8")
    return p


def problems(
    tmp_path: Path, text: str, labels: CategoryLabels = PNFL_LABELS
) -> list[str]:
    """The lines loading `text` reports, without the file's path."""
    path = write(tmp_path, text)
    with pytest.raises(RulesFileError) as exc:
        _load_rules([path], labels=labels)
    return [line.removeprefix(f"{path}: ") for line in exc.value.errors]


# ── short-name labels ─────────────────────────────────────────────────────────


def test_offense_short_label_maps_to_full_name(tmp_path: Path) -> None:
    rules = load_rules([write(tmp_path, OFF_SECTION)])
    assert "Run Middle" in rules.offense_categories
    assert rules.offense_categories["Run Middle"].min_count == 10


def test_defense_short_label_maps_to_full_name(tmp_path: Path) -> None:
    text = "[defense.RunDazzle]\nrequired = false\nmin_count = 4\n"
    rules = load_rules([write(tmp_path, text)])
    assert "Razzle Dazzle Run" in rules.defense_categories


def test_unknown_offense_label(tmp_path: Path) -> None:
    text = "[offense.ZZZ]\nrequired = true\nmin_count = 1\n"
    assert problems(tmp_path, text) == ["Unknown section 'offense.ZZZ'."]


def test_unknown_defense_label(tmp_path: Path) -> None:
    text = "[defense.Nonsense]\nrequired = true\nmin_count = 1\n"
    assert problems(tmp_path, text) == ["Unknown section 'defense.Nonsense'."]


def test_side_not_a_table_rejected(tmp_path: Path) -> None:
    text = 'offense = "RM"\n'
    assert problems(tmp_path, text) == ["Invalid 'offense=RM'."]


def test_section_not_a_table_rejected(tmp_path: Path) -> None:
    text = "[offense]\nRM = 5\n"
    assert problems(tmp_path, text) == ["Invalid 'RM=5' in section 'offense'."]


def test_unknown_label_written_as_a_key(tmp_path: Path) -> None:
    text = "[offense]\nZZZ = 5\n"
    assert problems(tmp_path, text) == ["Unknown key 'ZZZ' in section 'offense'."]


def test_league_label_section_needs_the_league_labels(tmp_path: Path) -> None:
    assert problems(tmp_path, OFF_SECTION, CategoryLabels()) == [
        "Unknown section 'offense.RM'."
    ]


def test_game_name_section_loads_without_league_labels(tmp_path: Path) -> None:
    text = '[offense."Run Middle"]\nrequired = true\n'
    rules = _load_rules([write(tmp_path, text)], labels=CategoryLabels())
    assert "Run Middle" in rules.offense_categories


def test_game_name_section_rejected_when_league_labels_it(tmp_path: Path) -> None:
    text = '[offense."Run Middle"]\nrequired = true\n'
    assert problems(tmp_path, text) == ["Unknown section 'offense.Run Middle'."]


@pytest.mark.parametrize(
    "label", ["Pass Long Left", "Pass Long Middle", "Razzle Dazzle Run"]
)
def test_offense_game_name_label_loads(tmp_path: Path, label: str) -> None:
    """Categories without a league abbreviation are labeled by their game name."""
    text = f'[offense."{label}"]\nmax_count = 0\n'
    rules = load_rules([write(tmp_path, text)])
    assert rules.offense_categories[label].max_count == 0


def test_user_specific_label_loads_on_each_side(tmp_path: Path) -> None:
    text = (
        '[offense."User Specific"]\nmax_count = 0\n'
        '[defense."User Specific"]\nmax_count = 1\n'
    )
    rules = load_rules([write(tmp_path, text)])
    assert rules.offense_categories["User Specific"].max_count == 0
    assert rules.defense_categories["User Specific"].max_count == 1


def test_game_name_label_on_wrong_side_is_rejected(tmp_path: Path) -> None:
    text = '[defense."Pass Long Left"]\nmax_count = 0\n'
    assert problems(tmp_path, text) == ["Unknown section 'defense.Pass Long Left'."]


@pytest.mark.parametrize("name", ["Run Clock", "Stop Clock"])
def test_required_special_rejects_clock_categories(tmp_path: Path, name: str) -> None:
    """The clock categories have no custom slot, so they can't be required."""
    text = f'required_special_categories = ["{name}"]\n'
    assert problems(tmp_path, text) == ["Invalid 'required_special_categories'."]


def test_required_special_rejects_unknown_name(tmp_path: Path) -> None:
    """A name no special category has."""
    text = 'required_special_categories = ["Spike"]\n'
    assert problems(tmp_path, text) == ["Invalid 'required_special_categories'."]


def test_required_special_accepts_all_ten_names(tmp_path: Path) -> None:
    """Field Goal/PAT is the first category with a custom slot, Squib Kick the last."""
    names = (
        "Field Goal/PAT", "Kickoff", "Punt", "Onside Kick", "Fake FG Run",
        "Fake FG Pass", "Fake Punt Run", "Fake Punt Pass", "Free Kick",
        "Squib Kick",
    )  # fmt: skip
    listed = ", ".join(f'"{name}"' for name in names)
    text = f"required_special_categories = [{listed}]\n"
    rules = load_rules([write(tmp_path, text)])
    assert rules.required_special_categories == frozenset(range(1, 11))


def test_required_special_must_be_list(tmp_path: Path) -> None:
    text = 'required_special_categories = "Punt"\n'
    assert problems(tmp_path, text) == ["Invalid 'required_special_categories=Punt'."]


def test_required_special_entries_must_be_strings(tmp_path: Path) -> None:
    text = "required_special_categories = [3]\n"
    assert problems(tmp_path, text) == ["Invalid 'required_special_categories'."]


def test_custom_special_play_required_defaults_false(tmp_path: Path) -> None:
    assert load_rules([write(tmp_path, "")]).custom_special_play_required is False


def test_custom_special_play_required_parses(tmp_path: Path) -> None:
    text = "custom_special_play_required = true\n"
    assert load_rules([write(tmp_path, text)]).custom_special_play_required is True


def test_custom_special_play_required_must_be_bool(tmp_path: Path) -> None:
    text = 'custom_special_play_required = "yes"\n'
    assert problems(tmp_path, text) == ["Invalid 'custom_special_play_required=yes'."]


# ── min_count / max_count ─────────────────────────────────────────────────────


def test_required_and_min_count_default_when_omitted(tmp_path: Path) -> None:
    """Omitted `required`/`min_count` default to False/0; a cap-only rule is valid."""
    text = "[offense.RM]\nmax_count = 12\n"
    rules = load_rules([write(tmp_path, text)])
    rule = rules.offense_categories["Run Middle"]
    assert rule.required is False
    assert rule.min_count == 0
    assert rule.max_count == 12


def test_empty_section_rejected(tmp_path: Path) -> None:
    text = "[offense.RM]\n"
    assert problems(tmp_path, text) == ["Invalid section 'offense.RM'."]


def test_max_count_absent_is_none(tmp_path: Path) -> None:
    rules = load_rules([write(tmp_path, OFF_SECTION)])
    assert rules.offense_categories["Run Middle"].max_count is None


def test_max_count_must_be_int(tmp_path: Path) -> None:
    text = '[offense.RM]\nrequired = true\nmin_count = 4\nmax_count = "x"\n'
    assert problems(tmp_path, text) == [
        "Invalid 'max_count=x' in section 'offense.RM'."
    ]


def test_required_must_be_bool(tmp_path: Path) -> None:
    text = "[offense.RM]\nrequired = 1\nmin_count = 4\n"
    assert problems(tmp_path, text) == ["Invalid 'required=1' in section 'offense.RM'."]


def test_min_count_must_be_int(tmp_path: Path) -> None:
    text = '[offense.RM]\nmin_count = "x"\n'
    assert problems(tmp_path, text) == [
        "Invalid 'min_count=x' in section 'offense.RM'."
    ]


def test_count_rejects_a_boolean(tmp_path: Path) -> None:
    """TOML's `true` is not a count, though Python counts it as an int."""
    text = "[offense.RM]\nmin_count = true\n"
    assert problems(tmp_path, text) == [
        "Invalid 'min_count=true' in section 'offense.RM'."
    ]


# ── run/pass cap gating still applies ─────────────────────────────────────────


def test_run_cap_rejected_on_pass(tmp_path: Path) -> None:
    text = "[offense.PSL]\nrequired = true\nmin_count = 5\nmax_qb_runs_count = 1\n"
    assert problems(tmp_path, text) == [
        "Unknown key 'max_qb_runs_count' in section 'offense.PSL'."
    ]


def test_pass_cap_rejected_on_run(tmp_path: Path) -> None:
    text = "[offense.RM]\nmax_rollouts_count = 1\n"
    assert problems(tmp_path, text) == [
        "Unknown key 'max_rollouts_count' in section 'offense.RM'."
    ]


def test_offense_cap_rejected_on_defense(tmp_path: Path) -> None:
    text = "[defense.PassShort]\nmax_qb_runs_count = 1\n"
    assert problems(tmp_path, text) == [
        "Unknown key 'max_qb_runs_count' in section 'defense.PassShort'."
    ]


def test_two_attributes_take_one_form_each(tmp_path: Path) -> None:
    """A form for each of two attributes is not two forms of one."""
    text = (
        "[offense.PSL]\nrequired = true\nmin_count = 5\n"
        'max_rollouts_count = 2\nmax_timed_ratio = "1/2"\n'
    )
    rules = load_rules([write(tmp_path, text)])
    assert rules.offense_categories["Pass Short Left"] == OffenseCategoryRule(
        required=True,
        min_count=5,
        max_rollouts_count=2,
        max_timed_ratio=Fraction(1, 2),
    )


# ── one form per attribute ────────────────────────────────────────────────────

# (section, attribute) for every capped attribute.
ATTRIBUTES = [
    ("[offense.RM]", "max_qb_runs"),
    ("[offense.PSL]", "max_rollouts"),
    ("[offense.PSL]", "max_timed"),
    ("[defense.PassShort]", "max_two_dl"),
]

# Each section the tables here use: its side and the game name its rule is
# filed under.
SECTIONS = {
    "[offense.RM]": ("offense", "Run Middle"),
    "[offense.PSL]": ("offense", "Pass Short Left"),
    "[defense.PassShort]": ("defense", "Pass Short"),
}


def rule_of(rules: Rules, section: str) -> OffenseCategoryRule | DefenseCategoryRule:
    side, name = SECTIONS[section]
    if side == "offense":
        return rules.offense_categories[name]
    return rules.defense_categories[name]


@pytest.mark.parametrize("section,attr", ATTRIBUTES)
def test_two_forms_of_one_attribute_rejected(
    tmp_path: Path, section: str, attr: str
) -> None:
    text = f'{section}\n{attr}_count = 2\n{attr}_ratio = "1/2"\n'
    assert problems(tmp_path, text) == [f"Invalid section '{section.strip('[]')}'."]


@pytest.mark.parametrize("section,attr", ATTRIBUTES)
@pytest.mark.parametrize(
    "form,value,parsed",
    [("count", "2", 2), ("ratio", '"1/2"', Fraction(1, 2)), ("percent", "50", 50)],
)
def test_one_form_of_one_attribute_accepted(
    tmp_path: Path, section: str, attr: str, form: str, value: str, parsed: object
) -> None:
    text = f"{section}\n{attr}_{form} = {value}\n"
    rule = rule_of(load_rules([write(tmp_path, text)]), section)
    assert getattr(rule, f"{attr}_{form}") == parsed
    others = [f for f in ("count", "ratio", "percent") if f != form]
    assert all(getattr(rule, f"{attr}_{f}") is None for f in others)


# ── count ranges (>= 0, no upper bound) ───────────────────────────────────────
# `min_count` has its own validator and every other count shares one, so one
# key exercises each.

# (section, key) for each count validator.
COUNT_SETTINGS = [
    ("[offense.RM]", "min_count"),
    ("[offense.RM]", "max_count"),
]


@pytest.mark.parametrize("section,key", COUNT_SETTINGS)
def test_count_zero_ok(tmp_path: Path, section: str, key: str) -> None:
    text = f"{section}\n{key} = 0\n"  # 0 = lower limit
    assert getattr(rule_of(load_rules([write(tmp_path, text)]), section), key) == 0


@pytest.mark.parametrize("section,key", COUNT_SETTINGS)
def test_count_negative_rejected(tmp_path: Path, section: str, key: str) -> None:
    text = f"{section}\n{key} = -1\n"  # -1 = one below 0
    assert problems(tmp_path, text) == [
        f"Invalid '{key}=-1' in section '{section.strip('[]')}'."
    ]


# ── ratio ranges (fraction in [0, 1]) ─────────────────────────────────────────
# One shared validator, so one key exercises it.


@pytest.mark.parametrize("val", ["0/1", "1/1", "1/2"])  # 0/1 and 1/1 = the limits
def test_ratio_in_range_ok(tmp_path: Path, val: str) -> None:
    text = f'[offense.PSL]\nmax_timed_ratio = "{val}"\n'
    rules = load_rules([write(tmp_path, text)])
    assert rules.offense_categories["Pass Short Left"].max_timed_ratio == Fraction(val)


@pytest.mark.parametrize("val", ["-1/100", "101/100"])  # just below 0 / just above 1
def test_ratio_out_of_range_rejected(tmp_path: Path, val: str) -> None:
    text = f'[offense.PSL]\nmax_timed_ratio = "{val}"\n'
    assert problems(tmp_path, text) == [
        f"Invalid 'max_timed_ratio={val}' in section 'offense.PSL'."
    ]


def test_ratio_must_be_string(tmp_path: Path) -> None:
    text = "[offense.PSL]\nmax_timed_ratio = 0.5\n"
    assert problems(tmp_path, text) == [
        "Invalid 'max_timed_ratio=0.5' in section 'offense.PSL'."
    ]


@pytest.mark.parametrize("val", ["1", "0.5"], ids=["whole number", "decimal"])
def test_ratio_must_be_n_over_m(tmp_path: Path, val: str) -> None:
    """A ratio is written n/m; a whole number or a decimal is not one."""
    text = f'[offense.PSL]\nmax_timed_ratio = "{val}"\n'
    assert problems(tmp_path, text) == [
        f"Invalid 'max_timed_ratio={val}' in section 'offense.PSL'."
    ]


@pytest.mark.parametrize(
    "val", ["half", "1/0"], ids=["not a number", "zero denominator"]
)
def test_ratio_not_a_fraction_rejected(tmp_path: Path, val: str) -> None:
    text = f'[offense.PSL]\nmax_timed_ratio = "{val}"\n'
    assert problems(tmp_path, text) == [
        f"Invalid 'max_timed_ratio={val}' in section 'offense.PSL'."
    ]


# ── percent ranges (whole number 0-100) ───────────────────────────────────────
# One shared validator, so one key exercises it.


@pytest.mark.parametrize("val", [0, 100, 50])  # 0 and 100 = the limits
def test_percent_in_range_ok(tmp_path: Path, val: int) -> None:
    text = f"[offense.PSL]\nmax_timed_percent = {val}\n"
    rules = load_rules([write(tmp_path, text)])
    assert rules.offense_categories["Pass Short Left"].max_timed_percent == val


@pytest.mark.parametrize("val", [-1, 101])  # just below 0 / just above 100
def test_percent_out_of_range_rejected(tmp_path: Path, val: int) -> None:
    text = f"[offense.PSL]\nmax_timed_percent = {val}\n"
    assert problems(tmp_path, text) == [
        f"Invalid 'max_timed_percent={val}' in section 'offense.PSL'."
    ]


def test_percent_must_be_int(tmp_path: Path) -> None:
    text = '[offense.PSL]\nmax_timed_percent = "50"\n'
    assert problems(tmp_path, text) == [
        "Invalid 'max_timed_percent=50' in section 'offense.PSL'."
    ]


# ── allowed categories ────────────────────────────────────────────────────────


def test_allowed_categories_parse(tmp_path: Path) -> None:
    """Entries are the league's names; the rules hold the game names."""
    text = (
        'allowed_offensive_categories = ["RM", "PSL"]\n'
        'allowed_defensive_categories = ["RunDazzle"]\n'
    )
    rules = load_rules([write(tmp_path, text)])
    assert rules.allowed_offensive_categories == frozenset(
        {"Run Middle", "Pass Short Left"}
    )
    assert rules.allowed_defensive_categories == frozenset({"Razzle Dazzle Run"})


def test_allowed_game_name_rejected(tmp_path: Path) -> None:
    """Only league names count, even for a category the league has no name for."""
    text = 'allowed_offensive_categories = ["Pass Long Left"]\n'
    assert problems(tmp_path, text) == ["Invalid 'allowed_offensive_categories'."]


def test_allowed_needs_the_league_names(tmp_path: Path) -> None:
    text = 'allowed_offensive_categories = ["RM"]\n'
    assert problems(tmp_path, text, CategoryLabels()) == [
        "Invalid 'allowed_offensive_categories'."
    ]


def test_allowed_unknown_offense_label(tmp_path: Path) -> None:
    text = 'allowed_offensive_categories = ["Bogus"]\n'
    with pytest.raises(RulesFileError) as exc:
        load_rules([write(tmp_path, text)])
    assert str(exc.value) == (
        f"{tmp_path / 'rules.toml'}: Invalid 'allowed_offensive_categories'."
    )


def test_allowed_unknown_defense_label(tmp_path: Path) -> None:
    text = 'allowed_defensive_categories = ["Bogus"]\n'
    assert problems(tmp_path, text) == ["Invalid 'allowed_defensive_categories'."]


def test_allowed_must_be_list(tmp_path: Path) -> None:
    text = 'allowed_offensive_categories = "RM"\n'
    assert problems(tmp_path, text) == ["Invalid 'allowed_offensive_categories=RM'."]


def test_allowed_entries_must_be_strings(tmp_path: Path) -> None:
    text = "allowed_offensive_categories = [1]\n"
    assert problems(tmp_path, text) == ["Invalid 'allowed_offensive_categories'."]


def test_allowed_absent_is_empty(tmp_path: Path) -> None:
    rules = load_rules([write(tmp_path, OFF_SECTION)])
    assert rules.allowed_offensive_categories == frozenset()
    assert rules.allowed_defensive_categories == frozenset()


def test_allowed_empty_list_loads_empty(tmp_path: Path) -> None:
    """An explicit `[]` is the same as omitting the key: nothing enforced."""
    text = "allowed_offensive_categories = []\n"
    rules = load_rules([write(tmp_path, text)])
    assert rules.allowed_offensive_categories == frozenset()


# ── [profile_compatibility] ───────────────────────────────────────────────────


def test_profile_compatibility_defaults_when_omitted(tmp_path: Path) -> None:
    """Omitted section leaves the compatibility check off."""
    rules = load_rules([write(tmp_path, "")])
    assert rules.require_all_gameplan_categories_in_profile is False


def test_profile_compatibility_parses(tmp_path: Path) -> None:
    text = (
        "[profile_compatibility]\nrequire_all_gameplan_categories_in_profile = true\n"
    )
    rules = load_rules([write(tmp_path, text)])
    assert rules.require_all_gameplan_categories_in_profile is True


def test_profile_compatibility_unknown_key(tmp_path: Path) -> None:
    text = "[profile_compatibility]\nbogus = true\n"
    assert problems(tmp_path, text) == [
        "Unknown key 'bogus' in section 'profile_compatibility'."
    ]


def test_profile_compatibility_must_be_bool(tmp_path: Path) -> None:
    text = '[profile_compatibility]\nrequire_all_gameplan_categories_in_profile = "x"\n'
    assert problems(tmp_path, text) == [
        "Invalid 'require_all_gameplan_categories_in_profile=x' "
        "in section 'profile_compatibility'."
    ]


def test_profile_compatibility_must_be_table(tmp_path: Path) -> None:
    text = "profile_compatibility = true\n"
    assert problems(tmp_path, text) == ["Invalid 'profile_compatibility=true'."]


def test_layering_overrides_profile_compatibility(tmp_path: Path) -> None:
    a = tmp_path / "a.toml"
    a.write_text(
        "[profile_compatibility]\nrequire_all_gameplan_categories_in_profile = true\n",
        encoding="utf-8",
    )
    b = tmp_path / "b.toml"
    b.write_text(
        "[profile_compatibility]\nrequire_all_gameplan_categories_in_profile = false\n",
        encoding="utf-8",
    )
    assert load_rules([a, b]) == Rules()


# ── top-level keys ────────────────────────────────────────────────────────────


def test_schema_version_is_an_unknown_key(tmp_path: Path) -> None:
    assert problems(tmp_path, "schema_version = 1\n") == [
        "Unknown key 'schema_version'."
    ]


def test_unknown_top_level_key_and_section(tmp_path: Path) -> None:
    assert problems(tmp_path, "foo = 1\n[ofense]\n") == [
        "Unknown key 'foo'.",
        "Unknown section 'ofense'.",
    ]


def test_unknown_key_in_a_category_section(tmp_path: Path) -> None:
    text = "[offense.RR]\nmax_cont = 3\n"
    assert problems(tmp_path, text) == [
        "Unknown key 'max_cont' in section 'offense.RR'."
    ]


# ── layering / paths ──────────────────────────────────────────────────────────


def test_empty_paths_rejected() -> None:
    with pytest.raises(RulesFileError, match="At least one"):
        load_rules([])


def test_layering_replaces_category_rule(tmp_path: Path) -> None:
    """A later file's same-labelled section replaces the earlier one wholesale;
    the earlier file's other sections stay."""
    a = tmp_path / "a.toml"
    a.write_text(
        "[offense.RM]\nrequired = true\nmin_count = 10\n"
        "[offense.RL]\nmin_count = 5\n"
        "[defense.RunLeft]\nmin_count = 6\n",
        "utf-8",
    )
    b = tmp_path / "b.toml"
    b.write_text("[offense.RM]\nmin_count = 4\n", "utf-8")
    assert load_rules([a, b]) == Rules(
        offense_categories={
            "Run Middle": OffenseCategoryRule(min_count=4),
            "Run Left": OffenseCategoryRule(min_count=5),
        },
        defense_categories={"Run Left": DefenseCategoryRule(min_count=6)},
    )


def test_layering_replaces_allowed_list(tmp_path: Path) -> None:
    """A later file's allowed list replaces the earlier one; an omitted key
    keeps the earlier list."""
    a = tmp_path / "a.toml"
    a.write_text(
        'allowed_offensive_categories = ["RM", "RL"]\n'
        'allowed_defensive_categories = ["RunLeft"]\n',
        "utf-8",
    )
    b = tmp_path / "b.toml"
    b.write_text('allowed_offensive_categories = ["PSL"]\n', "utf-8")
    assert load_rules([a, b]) == Rules(
        allowed_offensive_categories=frozenset({"Pass Short Left"}),
        allowed_defensive_categories=frozenset({"Run Left"}),
    )


def test_layering_replaces_special_keys(tmp_path: Path) -> None:
    """A later file's special keys replace the earlier ones; an omitted key
    keeps the earlier value."""
    a = tmp_path / "a.toml"
    a.write_text(
        'required_special_categories = ["Punt", "Kickoff"]\n'
        "custom_special_play_required = true\n",
        "utf-8",
    )
    b = tmp_path / "b.toml"
    b.write_text('required_special_categories = ["Field Goal/PAT"]\n', "utf-8")
    rules = load_rules([a, b])
    assert rules == Rules(
        required_special_categories=frozenset({1}),
        custom_special_play_required=True,
    )
    c = tmp_path / "c.toml"
    c.write_text("custom_special_play_required = false\n", "utf-8")
    assert load_rules([a, c]).custom_special_play_required is False


def test_bom_is_skipped(tmp_path: Path) -> None:
    """A UTF-8 byte-order mark (Notepad, Excel) is dropped, not a parse error."""
    p = tmp_path / "rules.toml"
    p.write_text(OFF_SECTION, encoding="utf-8-sig")
    assert load_rules([p]).offense_categories["Run Middle"].min_count == 10


def test_invalid_toml_rejected(tmp_path: Path) -> None:
    text = "not = valid = toml\n"
    path = write(tmp_path, text)
    with pytest.raises(RulesFileError) as exc:
        load_rules([path])
    assert exc.value.errors == [f"{path}: {toml_error(text)}"]


def test_not_utf8_is_an_error(tmp_path: Path) -> None:
    p = tmp_path / "rules.toml"
    p.write_bytes(b"# Montr\xe9al\n")
    with pytest.raises(RulesFileError) as exc:
        load_rules([p])
    assert str(exc.value) == f"{p}: Invalid TOML: Not UTF-8."


# ── every shipped league's rules load ─────────────────────────────────────────


@pytest.mark.parametrize("path", shipped_files("*/gameplan.toml"), ids=shipped_id)
def test_shipped_rules_load(path: Path) -> None:
    _load_rules([path], labels=league_labels(path))


# ── collect-all-errors ────────────────────────────────────────────────────────


def test_collects_multiple_errors(tmp_path: Path) -> None:
    """One file with several independent problems reports them all at once."""
    text = (
        "bogus_top_key = 1\n"
        "[offense.RM]\nmin_count = -1\n"
        "[offense.ZZZ]\nrequired = true\n"
    )
    assert problems(tmp_path, text) == [
        "Unknown key 'bogus_top_key'.",
        "Unknown section 'offense.ZZZ'.",
        "Invalid 'min_count=-1' in section 'offense.RM'.",
    ]


def test_bad_values_in_file_order(tmp_path: Path) -> None:
    text = (
        'allowed_defensive_categories = ["XX"]\n'
        '[offense.RM]\nmin_count = -1\nmax_count = "x"\n'
        "[offense.PSL]\n"
        "[defense.RunLeft]\nrequired = 1\n"
    )
    assert problems(tmp_path, text) == [
        "Invalid 'allowed_defensive_categories'.",
        "Invalid 'min_count=-1' in section 'offense.RM'.",
        "Invalid 'max_count=x' in section 'offense.RM'.",
        "Invalid section 'offense.PSL'.",
        "Invalid 'required=1' in section 'defense.RunLeft'.",
    ]


def test_a_side_split_up_reads_where_it_first_stands(tmp_path: Path) -> None:
    # TOML gathers [offense.PSL] under the [offense.*] sections above it.
    text = (
        '[offense.RM]\nmax_count = "x"\n'
        "[defense.RunLeft]\nrequired = 1\n"
        "[offense.PSL]\n"
    )
    assert problems(tmp_path, text) == [
        "Invalid 'max_count=x' in section 'offense.RM'.",
        "Invalid section 'offense.PSL'.",
        "Invalid 'required=1' in section 'defense.RunLeft'.",
    ]


def test_collects_errors_across_files(tmp_path: Path) -> None:
    """Each file's problem is reported under its own path, and a file that
    cannot be read does not stop the files after it."""
    gone = tmp_path / "gone.toml"
    b = tmp_path / "b.toml"
    b.write_text("[offense.RM]\nmin_count = -1\n", "utf-8")
    with pytest.raises(RulesFileError) as exc:
        load_rules([gone, b])
    assert exc.value.errors == [
        f"{gone}: {FILE_NOT_FOUND}",
        f"{b}: Invalid 'min_count=-1' in section 'offense.RM'.",
    ]
