"""Unit tests for the profile rules loader."""

from __future__ import annotations

from functools import partial
from pathlib import Path

import pytest

from athc.fbpro98_play import CategoryLabels
from athc.fbpro98_profile import (
    Down,
    FieldPosition,
    MinutesRemaining,
    ProfileCategory,
    YardsToGo,
)
from athc.profile import (
    PercentBound,
    ProfileRules,
    RulesFileError,
    SituationRule,
    SubstitutionRule,
)
from athc.profile import load_rules as _load_rules
from tests.conftest import (
    FILE_NOT_FOUND,
    PNFL_DEFENSE,
    PNFL_LABELS,
    PNFL_OFFENSE,
    league_labels,
    shipped_files,
    shipped_id,
)
from tests.unit.profile.conftest import (
    DATA,
    DEFENSE_CATEGORIES_BY_NAME,
    OFFENSE_CATEGORIES_BY_NAME,
    exact_substitution,
)

# Every test loads with the PNFL labels unless it says otherwise.
load_rules = partial(_load_rules, labels=PNFL_LABELS)

# Expected categories are written out from docs/formats/prf.md section
# 2.3.2, the profile's play categories table.

MINIMAL = "audibles_allowed = false\nmin_categories = 2\n"

# A valid situation section to append to MINIMAL, then mutate. `min_categories`
# is its constraint, so appending allowed/disallowed/mandatory stays valid.
SECTION = """
[offense.x]
time = ">5:00"
down = "first"
yards = "0-1"
fields = ["inside_def_5"]
min_categories = 2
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


def find(rules: tuple[SituationRule, ...], **filters: object) -> SituationRule:
    for r in rules:
        if all(getattr(r, k) == v for k, v in filters.items()):
            return r
    raise KeyError(filters)


def min_rule(n: int, *, time: MinutesRemaining | None = None) -> SituationRule:
    """The rule a section holding only `min_categories = n` (and `time`) gives."""
    return SituationRule(
        time=time,
        down=None,
        yards=None,
        fields=None,
        allowed_categories=None,
        disallowed_categories=frozenset(),
        mandatory_alternatives=(),
        min_categories=n,
    )


# ── normal ────────────────────────────────────────────────────────────────────


def test_load_valid_full() -> None:
    """Every top-level part of the full rule set loads as written."""
    rules = load_rules([DATA / "profile_rules.toml"])
    ranged = SubstitutionRule(
        out_percent=PercentBound(maximum=95),
        in_percent=PercentBound(minimum=96, maximum=100),
    )
    assert rules.audibles_allowed is False
    assert rules.min_categories == 2
    assert rules.require_all_profile_categories_in_gameplan is True
    assert rules.substitutions == {
        "QB": exact_substitution(75, 80),
        "OL": ranged,
        "RB": ranged,
        "WR": ranged,
        "DL": ranged,
        "LB": ranged,
        "DB": ranged,
    }
    # Every run and pass category but three, then the seven special ones.
    assert rules.offense_allowed_categories == frozenset(range(0x00, 0x17)) - {
        0x01,  # Razzle Dazzle Run
        0x07,  # Pass Long Left
        0x08,  # Pass Long Middle
    }
    # A defensive pass is its Left category alone; defense has no Run Clock.
    assert rules.defense_allowed_categories == frozenset(
        {*range(0x00, 0x08), 0x0A, 0x0D, *range(0x10, 0x16)}
    )
    assert (len(rules.offense_situations), len(rules.defense_situations)) == (15, 4)


def test_disallowed_parsed() -> None:
    rules = load_rules([DATA / "profile_rules.toml"])
    rule = find(rules.offense_situations, down=Down.THIRD, yards=YardsToGo.ZERO_TO_ONE)
    assert rule.disallowed_categories == frozenset({0x06})  # Razzle Dazzle Pass
    assert rule.allowed_categories is None


def test_mandatory_parsed() -> None:
    rules = load_rules([DATA / "profile_rules.toml"])
    rule = find(rules.offense_situations, down=Down.THIRD, yards=YardsToGo.OVER_TEN)
    assert rule.mandatory_alternatives == (frozenset({0x09}),)  # Pass Long Right


def test_mandatory_multiple_categories(tmp_path: Path) -> None:
    """A flat list makes every listed category its own requirement (AND)."""
    text = MINIMAL + SECTION + 'mandatory = ["RL", "RM"]\n'
    rules = load_rules([write(tmp_path, text)])
    assert rules.offense_situations[0].mandatory_alternatives == (
        frozenset({0x02}),  # Run Left
        frozenset({0x03}),  # Run Middle
    )


def test_min_categories_on_rule(tmp_path: Path) -> None:
    text = MINIMAL + '[offense.late]\ntime = ">5:00"\nmin_categories = 3\n'
    rules = load_rules([write(tmp_path, text)])
    rule = rules.offense_situations[0]
    assert rule.min_categories == 3
    assert rule.time == MinutesRemaining.OVER_FIVE


def test_omitted_buckets_are_none(tmp_path: Path) -> None:
    """Any omitted bucket filter is None (matches all)."""
    text = MINIMAL + '[offense.any]\nallowed = ["RM"]\n'
    rules = load_rules([write(tmp_path, text)])
    rule = rules.offense_situations[0]
    assert (rule.time, rule.down, rule.yards, rule.fields) == (None, None, None, None)


# Every filter value -> the game bucket it selects.
@pytest.mark.parametrize(
    ("key", "value", "expected"),
    [
        ("time", '">5:00"', MinutesRemaining.OVER_FIVE),
        ("time", '">2:00-5:00"', MinutesRemaining.TWO_TO_FIVE),
        ("time", '">1:00-2:00"', MinutesRemaining.ONE_TO_TWO),
        ("time", '">0:15-1:00"', MinutesRemaining.FIFTEEN_SEC_TO_ONE),
        ("time", '"0:00-0:15"', MinutesRemaining.ZERO_TO_FIFTEEN_SEC),
        ("down", '"first"', Down.FIRST),
        ("down", '"second"', Down.SECOND),
        ("down", '"third"', Down.THIRD),
        ("down", '"fourth"', Down.FOURTH),
        ("yards", '"0-1"', YardsToGo.ZERO_TO_ONE),
        ("yards", '"2-5"', YardsToGo.TWO_TO_FIVE),
        ("yards", '"6-10"', YardsToGo.SIX_TO_TEN),
        ("yards", '">10"', YardsToGo.OVER_TEN),
        ("fields", '["inside_def_5"]', {FieldPosition.INSIDE_DEF_5}),
        ("fields", '["def_5_to_def_35"]', {FieldPosition.DEF_5_TO_DEF_35}),
        ("fields", '["def_35_to_off_35"]', {FieldPosition.DEF_35_TO_OFF_35}),
        ("fields", '["off_35_to_off_5"]', {FieldPosition.OFF_35_TO_OFF_5}),
        ("fields", '["inside_off_5"]', {FieldPosition.INSIDE_OFF_5}),
    ],
)
def test_filter_value_selects_its_bucket(
    tmp_path: Path, key: str, value: str, expected: object
) -> None:
    text = MINIMAL + f"[offense.x]\n{key} = {value}\nmin_categories = 2\n"
    rule = load_rules([write(tmp_path, text)]).offense_situations[0]
    assert getattr(rule, key) == expected


# Every category name a situation rule takes -> its category; a defensive pass
# has no direction, so each depth is its Left category alone.
@pytest.mark.parametrize(
    ("side", "name", "expected"),
    [
        ("offense", "GLR", {0x00}),
        ("offense", "RL", {0x02}),
        ("offense", "RM", {0x03}),
        ("offense", "RR", {0x04}),
        ("offense", "GLP", {0x05}),
        ("offense", "PRD", {0x06}),
        ("offense", "PLR", {0x09}),
        ("offense", "PML", {0x0A}),
        ("offense", "PMM", {0x0B}),
        ("offense", "PMR", {0x0C}),
        ("offense", "PSL", {0x0D}),
        ("offense", "PSM", {0x0E}),
        ("offense", "PSR", {0x0F}),
        ("defense", "GLrun", {0x00}),
        ("defense", "RunDazzle", {0x01}),
        ("defense", "RunLeft", {0x02}),
        ("defense", "RunMiddle", {0x03}),
        ("defense", "RunRight", {0x04}),
        ("defense", "GLpass", {0x05}),
        ("defense", "PassDazzle", {0x06}),
        ("defense", "PassLong", {0x07}),
        ("defense", "PassMedium", {0x0A}),
        ("defense", "PassShort", {0x0D}),
    ],
)
def test_situation_category_name_selects_its_categories(
    tmp_path: Path, side: str, name: str, expected: set[int]
) -> None:
    text = MINIMAL + f'[{side}.x]\nallowed = ["{name}"]\n'
    rules = load_rules([write(tmp_path, text)])
    situations = (
        rules.offense_situations if side == "offense" else rules.defense_situations
    )
    assert situations[0].allowed_categories == expected


def test_situation_allowed_empty_list_is_an_empty_set(tmp_path: Path) -> None:
    """`allowed = []` in a section is an empty set, not "no limit"."""
    text = MINIMAL + "[offense.x]\nallowed = []\n"
    rules = load_rules([write(tmp_path, text)])
    assert rules.offense_situations[0].allowed_categories == frozenset()


def test_audibles_allowed_defaults_when_omitted(tmp_path: Path) -> None:
    """Omitted `audibles_allowed` defaults to True (no audibles check)."""
    rules = load_rules([write(tmp_path, "min_categories = 2\n")])
    assert rules.audibles_allowed is True


def test_min_categories_defaults_when_omitted(tmp_path: Path) -> None:
    """Omitted `min_categories` defaults to 0 (no baseline minimum)."""
    rules = load_rules([write(tmp_path, "audibles_allowed = false\n")])
    assert rules.min_categories == 0


# ── allowed category lists ────────────────────────────────────────────────────


def load_error(tmp_path: Path, text: str, labels: CategoryLabels = PNFL_LABELS) -> str:
    """The whole message loading `text` with `labels` raises."""
    with pytest.raises(RulesFileError) as exc:
        _load_rules([write(tmp_path, text)], labels=labels)
    return str(exc.value)


def test_allowed_categories_parse(tmp_path: Path) -> None:
    """Each label resolves to its one category."""
    text = (
        MINIMAL + 'allowed_offensive_categories = ["RL", "PSR"]\n'
        'allowed_defensive_categories = ["PassShort"]\n'
    )
    rules = load_rules([write(tmp_path, text)])
    assert rules.offense_allowed_categories == frozenset({0x02, 0x0F})  # RL, PSR
    assert rules.defense_allowed_categories == frozenset({0x0D})


# Every special category a list takes, by the game's name -> its category. A
# league labels none of them; defense has no Run Clock.
_SPECIAL_NAMES = {
    "Field Goal/PAT": 0x10,
    "Fake FG Run": 0x11,
    "Fake FG Pass": 0x12,
    "Punt": 0x13,
    "Fake Punt Run": 0x14,
    "Fake Punt Pass": 0x15,
    "Run Clock": 0x16,
}


@pytest.mark.parametrize(
    "labels", [PNFL_LABELS, CategoryLabels()], ids=["pnfl", "none"]
)
@pytest.mark.parametrize(("name", "category"), _SPECIAL_NAMES.items())
def test_allowed_offensive_list_takes_special_categories_by_name(
    tmp_path: Path, labels: CategoryLabels, name: str, category: int
) -> None:
    """With or without league labels: the game's name is the only one."""
    text = f'allowed_offensive_categories = ["{name}"]\n'
    rules = _load_rules([write(tmp_path, text)], labels=labels)
    assert rules.offense_allowed_categories == frozenset({category})


@pytest.mark.parametrize(("name", "category"), _SPECIAL_NAMES.items())
def test_allowed_defensive_list_takes_its_special_categories_by_name(
    tmp_path: Path, name: str, category: int
) -> None:
    text = f'allowed_defensive_categories = ["{name}"]\n'
    if name == "Run Clock":  # not a defensive category
        assert load_error(tmp_path, text) == (
            f"{tmp_path / 'rules.toml'}: Invalid 'allowed_defensive_categories'."
        )
    else:
        rules = load_rules([write(tmp_path, text)])
        assert rules.defense_allowed_categories == frozenset({category})


@pytest.mark.parametrize(
    "name",
    ["Run Random", "Pass Long Random", "Pass Medium Random", "Pass Short Random"],
)
@pytest.mark.parametrize(
    "key", ["allowed_offensive_categories", "allowed_defensive_categories"]
)
def test_allowed_list_rejects_a_random_category(
    tmp_path: Path, key: str, name: str
) -> None:
    """A random category has no name a list takes, so a list always bans it."""
    assert load_error(tmp_path, f'{key} = ["{name}"]\n') == (
        f"{tmp_path / 'rules.toml'}: Invalid '{key}'."
    )


def test_allowed_list_label_wins_over_a_special_name(tmp_path: Path) -> None:
    """A league may label a category with a special category's name; in its
    list the name then means the league's category."""
    labels = CategoryLabels.from_tables({"Run Left": "Punt"}, {})
    text = 'allowed_offensive_categories = ["Punt"]\n'
    rules = _load_rules([write(tmp_path, text)], labels=labels)
    assert rules.offense_allowed_categories == frozenset({0x02})  # Run Left


@pytest.mark.parametrize(
    ("side", "name"),
    [("offense", name) for name in OFFENSE_CATEGORIES_BY_NAME]
    + [("defense", name) for name in DEFENSE_CATEGORIES_BY_NAME],
)
def test_allowed_list_label_stands_for_its_categories(
    tmp_path: Path, side: str, name: str
) -> None:
    """Whatever a league calls a category, its label in the list stands for
    exactly that category's profile categories."""
    if side == "offense":
        labels = CategoryLabels.from_tables({name: "X"}, {})
        text = 'allowed_offensive_categories = ["X"]\n'
    else:
        labels = CategoryLabels.from_tables({}, {name: "X"})
        text = 'allowed_defensive_categories = ["X"]\n'
    rules = _load_rules([write(tmp_path, text)], labels=labels)
    assert (rules.offense_allowed_categories, rules.defense_allowed_categories) == (
        (OFFENSE_CATEGORIES_BY_NAME[name], frozenset())
        if side == "offense"
        else (frozenset(), DEFENSE_CATEGORIES_BY_NAME[name])
    )


def test_allowed_categories_omitted_is_empty(tmp_path: Path) -> None:
    rules = load_rules([write(tmp_path, MINIMAL)])
    assert rules.offense_allowed_categories == frozenset()
    assert rules.defense_allowed_categories == frozenset()


def test_allowed_categories_empty_list_is_empty(tmp_path: Path) -> None:
    text = (
        MINIMAL + "allowed_offensive_categories = []\n"
        "allowed_defensive_categories = []\n"
    )
    rules = load_rules([write(tmp_path, text)])
    assert rules.offense_allowed_categories == frozenset()
    assert rules.defense_allowed_categories == frozenset()


def test_allowed_categories_reject_game_name(tmp_path: Path) -> None:
    text = MINIMAL + 'allowed_offensive_categories = ["Razzle Dazzle Run"]\n'
    assert load_error(tmp_path, text) == (
        f"{tmp_path / 'rules.toml'}: Invalid 'allowed_offensive_categories'."
    )


def test_allowed_categories_reject_unknown_defense_label(tmp_path: Path) -> None:
    text = MINIMAL + 'allowed_defensive_categories = ["RL"]\n'
    assert load_error(tmp_path, text) == (
        f"{tmp_path / 'rules.toml'}: Invalid 'allowed_defensive_categories'."
    )


def test_allowed_categories_reject_user_specific_label(tmp_path: Path) -> None:
    """Profiles have no User Specific category, so its league label is not one
    of the list's labels."""
    labels = CategoryLabels.from_tables(
        {**PNFL_OFFENSE, "User Specific": "US"}, PNFL_DEFENSE
    )
    text = MINIMAL + 'allowed_offensive_categories = ["US"]\n'
    assert load_error(tmp_path, text, labels=labels) == (
        f"{tmp_path / 'rules.toml'}: Invalid 'allowed_offensive_categories'."
    )


def test_allowed_categories_without_league_labels(tmp_path: Path) -> None:
    text = MINIMAL + 'allowed_offensive_categories = ["RL"]\n'
    assert load_error(tmp_path, text, labels=CategoryLabels()) == (
        f"{tmp_path / 'rules.toml'}: Invalid 'allowed_offensive_categories'."
    )


def test_allowed_categories_must_be_list(tmp_path: Path) -> None:
    text = MINIMAL + 'allowed_offensive_categories = "RL"\n'
    assert load_error(tmp_path, text) == (
        f"{tmp_path / 'rules.toml'}: Invalid 'allowed_offensive_categories=RL'."
    )


def test_allowed_categories_entries_must_be_strings(tmp_path: Path) -> None:
    text = MINIMAL + "allowed_offensive_categories = [1]\n"
    assert load_error(tmp_path, text) == (
        f"{tmp_path / 'rules.toml'}: Invalid 'allowed_offensive_categories'."
    )


def test_layering_replaces_allowed_list(tmp_path: Path) -> None:
    a = tmp_path / "a.toml"
    a.write_text('allowed_offensive_categories = ["RL", "RM"]\n', encoding="utf-8")
    b = tmp_path / "b.toml"
    b.write_text('allowed_offensive_categories = ["PSL"]\n', encoding="utf-8")
    assert load_rules([a, b]) == ProfileRules(
        offense_allowed_categories=frozenset({ProfileCategory(0x0D)})  # PSL
    )


def test_layering_empty_list_clears_allowed(tmp_path: Path) -> None:
    a = tmp_path / "a.toml"
    a.write_text(
        'allowed_offensive_categories = ["RL"]\n'
        'allowed_defensive_categories = ["PassShort"]\n',
        encoding="utf-8",
    )
    b = tmp_path / "b.toml"
    b.write_text(
        "allowed_offensive_categories = []\nallowed_defensive_categories = []\n",
        encoding="utf-8",
    )
    assert load_rules([a, b]) == ProfileRules()


def test_layering_omitted_keeps_allowed(tmp_path: Path) -> None:
    a = tmp_path / "a.toml"
    a.write_text(
        'allowed_offensive_categories = ["RL"]\n'
        'allowed_defensive_categories = ["PassShort"]\n',
        encoding="utf-8",
    )
    b = tmp_path / "b.toml"
    b.write_text("min_categories = 2\n", encoding="utf-8")
    assert load_rules([a, b]) == ProfileRules(
        min_categories=2,
        offense_allowed_categories=frozenset({ProfileCategory(0x02)}),  # RL
        defense_allowed_categories=frozenset({ProfileCategory(0x0D)}),  # PassShort
    )


# ── [gameplan_compatibility] ──────────────────────────────────────────────────


def test_gameplan_compatibility_defaults_when_omitted(tmp_path: Path) -> None:
    """Omitted section leaves the compatibility check off."""
    rules = load_rules([write(tmp_path, MINIMAL)])
    assert rules.require_all_profile_categories_in_gameplan is False


def test_gameplan_compatibility_parses(tmp_path: Path) -> None:
    text = (
        MINIMAL + "[gameplan_compatibility]\n"
        "require_all_profile_categories_in_gameplan = true\n"
    )
    rules = load_rules([write(tmp_path, text)])
    assert rules.require_all_profile_categories_in_gameplan is True


def test_gameplan_compatibility_unknown_key(tmp_path: Path) -> None:
    text = MINIMAL + "[gameplan_compatibility]\nbogus = true\n"
    assert problems(tmp_path, text) == [
        "Unknown key 'bogus' in section 'gameplan_compatibility'."
    ]


def test_gameplan_compatibility_must_be_bool(tmp_path: Path) -> None:
    text = (
        MINIMAL
        + '[gameplan_compatibility]\nrequire_all_profile_categories_in_gameplan = "x"\n'
    )
    assert problems(tmp_path, text) == [
        "Invalid 'require_all_profile_categories_in_gameplan=x' "
        "in section 'gameplan_compatibility'."
    ]


def test_gameplan_compatibility_must_be_table(tmp_path: Path) -> None:
    text = MINIMAL + "gameplan_compatibility = true\n"
    assert problems(tmp_path, text) == ["Invalid 'gameplan_compatibility=true'."]


def test_layering_overrides_gameplan_compatibility(tmp_path: Path) -> None:
    a = tmp_path / "a.toml"
    a.write_text(
        "[gameplan_compatibility]\nrequire_all_profile_categories_in_gameplan = true\n",
        encoding="utf-8",
    )
    b = tmp_path / "b.toml"
    b.write_text(
        "[gameplan_compatibility]\nrequire_all_profile_categories_in_gameplan = false\n",
        encoding="utf-8",
    )
    assert load_rules([a, b]).require_all_profile_categories_in_gameplan is False
    assert load_rules([a, b]) == ProfileRules()


def test_layering_overrides_scalar(tmp_path: Path) -> None:
    a = tmp_path / "a.toml"
    a.write_text(MINIMAL, encoding="utf-8")
    b = tmp_path / "b.toml"
    b.write_text("min_categories = 9\n", encoding="utf-8")
    rules = load_rules([a, b])
    assert rules.min_categories == 9
    assert rules.audibles_allowed is False  # untouched by the overlay
    assert rules == ProfileRules(audibles_allowed=False, min_categories=9)


def test_layering_overrides_audibles(tmp_path: Path) -> None:
    a = tmp_path / "a.toml"
    a.write_text("audibles_allowed = false\n", encoding="utf-8")
    b = tmp_path / "b.toml"
    b.write_text("audibles_allowed = true\n", encoding="utf-8")
    rules = load_rules([a, b])
    assert rules.audibles_allowed is True
    assert rules == ProfileRules()


def test_layering_replaces_situation_rule_by_label(tmp_path: Path) -> None:
    """A later file's section of the same side and name replaces the earlier
    rule in its place; other names accumulate, and the same name on offense and
    defense is two rules."""
    a = tmp_path / "a.toml"
    a.write_text(
        "[offense.x]\nmin_categories = 3\n"
        "[offense.y]\nmin_categories = 4\n"
        "[defense.x]\nmin_categories = 5\n",
        encoding="utf-8",
    )
    b = tmp_path / "b.toml"
    b.write_text(
        '[offense.x]\ntime = ">5:00"\nmin_categories = 6\n'
        "[offense.z]\nmin_categories = 7\n",
        encoding="utf-8",
    )
    assert load_rules([a, b]) == ProfileRules(
        offense_situations=(
            min_rule(6, time=MinutesRemaining.OVER_FIVE),
            min_rule(4),
            min_rule(7),
        ),
        defense_situations=(min_rule(5),),
    )


# ── errors ────────────────────────────────────────────────────────────────────


def test_empty_paths() -> None:
    with pytest.raises(RulesFileError, match="At least one"):
        load_rules([])


def test_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.toml"
    with pytest.raises(RulesFileError) as exc:
        load_rules([missing])
    assert str(exc.value) == f"{missing}: The system cannot find the file specified."


def test_toml_parse_error(tmp_path: Path) -> None:
    with pytest.raises(RulesFileError, match="Invalid TOML: "):
        load_rules([write(tmp_path, "not = valid = toml")])


def test_not_utf8_is_an_error(tmp_path: Path) -> None:
    p = tmp_path / "rules.toml"
    p.write_bytes(b"# Montr\xe9al\n")
    with pytest.raises(RulesFileError) as exc:
        load_rules([p])
    assert str(exc.value) == f"{p}: Invalid TOML: Not UTF-8."


def test_bom_is_skipped(tmp_path: Path) -> None:
    """A UTF-8 byte-order mark (Notepad, Excel) is dropped, not a parse error."""
    p = tmp_path / "rules.toml"
    p.write_text(MINIMAL, encoding="utf-8-sig")
    assert load_rules([p]).min_categories == 2


def test_negative_min_categories_rejected(tmp_path: Path) -> None:
    assert problems(tmp_path, "min_categories = -1\n") == [
        "Invalid 'min_categories=-1'."
    ]


def test_collects_multiple_errors(tmp_path: Path) -> None:
    """Every problem in a file is reported together, not just the first."""
    text = (
        "min_categories = -1\n"
        '[offense.a]\nallowed = ["NOPE"]\n'
        '[defense.b]\ntime = "halftime"\nmin_categories = 2\n'
    )
    assert problems(tmp_path, text) == [
        "Invalid 'min_categories=-1'.",
        "Invalid 'allowed' in section 'offense.a'.",
        "Invalid 'time=halftime' in section 'defense.b'.",
    ]


def test_names_first_then_values(tmp_path: Path) -> None:
    text = 'min_categories = -1\nfoo = 1\n[offense.a]\nallowed = ["NOPE"]\nbar = 2\n'
    assert problems(tmp_path, text) == [
        "Unknown key 'foo'.",
        "Unknown key 'bar' in section 'offense.a'.",
        "Invalid 'min_categories=-1'.",
        "Invalid 'allowed' in section 'offense.a'.",
    ]


def test_collects_errors_across_files(tmp_path: Path) -> None:
    a = tmp_path / "a.toml"
    a.write_text("min_categories = -1\n", encoding="utf-8")
    b = tmp_path / "b.toml"
    b.write_text('[offense.x]\nallowed = ["NOPE"]\n', encoding="utf-8")
    with pytest.raises(RulesFileError) as exc:
        load_rules([a, b])
    assert exc.value.errors == [
        f"{a}: Invalid 'min_categories=-1'.",
        f"{b}: Invalid 'allowed' in section 'offense.x'.",
    ]


def test_negative_rule_min_categories_rejected(tmp_path: Path) -> None:
    text = MINIMAL + '[offense.x]\ntime = ">5:00"\nmin_categories = -1\n'
    assert problems(tmp_path, text) == [
        "Invalid 'min_categories=-1' in section 'offense.x'."
    ]


def test_unknown_top_key(tmp_path: Path) -> None:
    assert problems(tmp_path, MINIMAL + "bogus = 1\n") == ["Unknown key 'bogus'."]


def test_misspelled_top_key(tmp_path: Path) -> None:
    text = "audibles_allowd = true\n"
    assert problems(tmp_path, text) == ["Unknown key 'audibles_allowd'."]


def test_schema_version_is_an_unknown_key(tmp_path: Path) -> None:
    assert problems(tmp_path, MINIMAL + "schema_version = 1\n") == [
        "Unknown key 'schema_version'."
    ]


def test_unknown_situation_key(tmp_path: Path) -> None:
    assert problems(tmp_path, MINIMAL + SECTION + "bogus = 1\n") == [
        "Unknown key 'bogus' in section 'offense.x'."
    ]


def test_misspelled_situation_key(tmp_path: Path) -> None:
    text = '[offense.goal_line]\ntme = "x"\nmin_categories = 1\n'
    assert problems(tmp_path, text) == [
        "Unknown key 'tme' in section 'offense.goal_line'."
    ]


def test_situation_needs_constraint(tmp_path: Path) -> None:
    text = MINIMAL + '[offense.empty]\ntime = ">5:00"\ndown = "first"\n'
    assert problems(tmp_path, text) == ["Invalid section 'offense.empty'."]


def test_bad_time(tmp_path: Path) -> None:
    text = MINIMAL + SECTION.replace('">5:00"', '"halftime"')
    assert problems(tmp_path, text) == [
        "Invalid 'time=halftime' in section 'offense.x'."
    ]


def test_filter_must_be_a_string(tmp_path: Path) -> None:
    text = MINIMAL + SECTION.replace('">5:00"', "5")
    assert problems(tmp_path, text) == ["Invalid 'time=5' in section 'offense.x'."]


def test_allowed_and_disallowed_exclusive(tmp_path: Path) -> None:
    text = MINIMAL + SECTION + 'allowed = ["RL"]\ndisallowed = ["RM"]\n'
    assert problems(tmp_path, text) == ["Invalid section 'offense.x'."]


def test_unknown_category(tmp_path: Path) -> None:
    text = MINIMAL + SECTION + 'allowed = ["NOPE"]\n'
    assert problems(tmp_path, text) == ["Invalid 'allowed' in section 'offense.x'."]


def test_category_entries_must_be_strings(tmp_path: Path) -> None:
    text = MINIMAL + SECTION + "allowed = [1]\n"
    assert problems(tmp_path, text) == ["Invalid 'allowed' in section 'offense.x'."]


def test_mandatory_must_be_list(tmp_path: Path) -> None:
    text = MINIMAL + SECTION + 'mandatory = "RL"\n'
    assert problems(tmp_path, text) == [
        "Invalid 'mandatory=RL' in section 'offense.x'."
    ]


def test_disallowed_empty_list_forbids_nothing(tmp_path: Path) -> None:
    text = MINIMAL + "[offense.x]\ndisallowed = []\n"
    rules = load_rules([write(tmp_path, text)])
    assert rules.offense_situations[0].disallowed_categories == frozenset()
    assert rules.offense_situations[0].allowed_categories is None


def test_disallowed_must_be_list(tmp_path: Path) -> None:
    text = MINIMAL + '[offense.x]\ndisallowed = "PRD"\n'
    assert problems(tmp_path, text) == [
        "Invalid 'disallowed=PRD' in section 'offense.x'."
    ]


def test_fields_must_be_a_non_empty_list(tmp_path: Path) -> None:
    text = MINIMAL + SECTION.replace('["inside_def_5"]', "[]")
    assert problems(tmp_path, text) == ["Invalid 'fields' in section 'offense.x'."]


def test_mandatory_unknown_category(tmp_path: Path) -> None:
    text = MINIMAL + SECTION + 'mandatory = ["NOPE"]\n'
    assert problems(tmp_path, text) == ["Invalid 'mandatory' in section 'offense.x'."]


def test_unknown_field_name(tmp_path: Path) -> None:
    text = MINIMAL + SECTION.replace('"inside_def_5"', '"midfield"')
    assert problems(tmp_path, text) == ["Invalid 'fields' in section 'offense.x'."]


def test_field_entries_must_be_strings(tmp_path: Path) -> None:
    path = write(tmp_path, MINIMAL + SECTION.replace('"inside_def_5"', "[1]"))
    with pytest.raises(RulesFileError) as exc:
        load_rules([path])
    assert exc.value.errors == [f"{path}: Invalid 'fields' in section 'offense.x'."]


# A list shows its key only.
@pytest.mark.parametrize("value,shown", [("5", "=5"), ("[1]", "")])
def test_side_must_be_a_table(tmp_path: Path, value: str, shown: str) -> None:
    """Both sides' problems are collected, not just the first."""
    path = write(tmp_path, MINIMAL + f"offense = {value}\ndefense = {value}\n")
    with pytest.raises(RulesFileError) as exc:
        load_rules([path])
    assert exc.value.errors == [
        f"{path}: Invalid 'offense{shown}'.",
        f"{path}: Invalid 'defense{shown}'.",
    ]


@pytest.mark.parametrize("value,shown", [("5", "5"), ('"abc"', "abc")])
def test_situation_must_be_a_table(tmp_path: Path, value: str, shown: str) -> None:
    path = write(tmp_path, MINIMAL + f"[offense]\nx = {value}\n")
    with pytest.raises(RulesFileError) as exc:
        load_rules([path])
    assert exc.value.errors == [f"{path}: Invalid 'x={shown}' in section 'offense'."]


def test_section_not_a_table_keeps_the_others(tmp_path: Path) -> None:
    """A section that is not a table is reported; the rest of the file is still
    checked."""
    text = MINIMAL + '[offense]\nx = 5\n[offense.y]\nallowed = ["NOPE"]\n'
    with pytest.raises(RulesFileError) as exc:
        load_rules([write(tmp_path, text)])
    path = tmp_path / "rules.toml"
    assert exc.value.errors == [
        f"{path}: Invalid 'x=5' in section 'offense'.",
        f"{path}: Invalid 'allowed' in section 'offense.y'.",
    ]


@pytest.mark.parametrize("side,label", [("offense", "PassShort"), ("defense", "PSR")])
def test_situation_rejects_the_other_sides_label(
    tmp_path: Path, side: str, label: str
) -> None:
    text = MINIMAL + f'[{side}.x]\nallowed = ["{label}"]\n'
    assert load_error(tmp_path, text) == (
        f"{tmp_path / 'rules.toml'}: Invalid 'allowed' in section '{side}.x'."
    )


def test_allowed_must_be_list(tmp_path: Path) -> None:
    text = MINIMAL + SECTION + 'allowed = "RL"\n'
    assert load_error(tmp_path, text) == (
        f"{tmp_path / 'rules.toml'}: Invalid 'allowed=RL' in section 'offense.x'."
    )


def test_audibles_allowed_must_be_bool(tmp_path: Path) -> None:
    assert load_error(tmp_path, "audibles_allowed = 1\n") == (
        f"{tmp_path / 'rules.toml'}: Invalid 'audibles_allowed=1'."
    )


def test_unreadable_file_still_checks_the_others(tmp_path: Path) -> None:
    """A file that cannot be read is one error; the next file is still read."""
    missing = tmp_path / "missing.toml"
    bad = tmp_path / "bad.toml"
    bad.write_text("min_categories = -1\n", encoding="utf-8")
    with pytest.raises(RulesFileError) as exc:
        load_rules([missing, bad])
    assert exc.value.errors == [
        f"{missing}: {FILE_NOT_FOUND}",
        f"{bad}: Invalid 'min_categories=-1'.",
    ]


# ── substitutions ───────────────────────────────────────────────────────────────

ALL_POSITIONS = ["OL", "QB", "RB", "WR", "K", "DL", "LB", "DB"]
SUB_KEYS = [
    "out_percent",
    "min_out_percent",
    "max_out_percent",
    "in_percent",
    "min_in_percent",
    "max_in_percent",
]


def _subs(body: str) -> str:
    return MINIMAL + "[substitutions]\n" + body


def _single_key_rule(key: str, value: int) -> SubstitutionRule:
    """The rule one `key = value` produces (every other bound unchecked)."""
    side = "out_percent" if key.endswith("out_percent") else "in_percent"
    field = {"": "exact", "min_": "minimum", "max_": "maximum"}[key.removesuffix(side)]
    return SubstitutionRule(**{side: PercentBound(**{field: value})})


def test_substitutions_single_group(tmp_path: Path) -> None:
    text = _subs("QB = { out_percent = 75, in_percent = 80 }\n")
    rules = load_rules([write(tmp_path, text)])
    assert rules.substitutions == {"QB": exact_substitution(75, 80)}


def test_substitutions_all_groups(tmp_path: Path) -> None:
    body = "".join(
        f"{p} = {{ out_percent = 70, in_percent = 80 }}\n" for p in ALL_POSITIONS
    )
    rules = load_rules([write(tmp_path, _subs(body))])
    assert set(rules.substitutions) == set(ALL_POSITIONS)
    assert all(s == exact_substitution(70, 80) for s in rules.substitutions.values())


def test_substitutions_min_max_both_sides(tmp_path: Path) -> None:
    text = _subs(
        "QB = { min_out_percent = 70, max_out_percent = 80, "
        "min_in_percent = 75, max_in_percent = 90 }\n"
    )
    rules = load_rules([write(tmp_path, text)])
    assert rules.substitutions["QB"] == SubstitutionRule(
        out_percent=PercentBound(minimum=70, maximum=80),
        in_percent=PercentBound(minimum=75, maximum=90),
    )


# Any one key alone is a valid group (limits 0 and 100 included); everything
# else in the group stays unchecked.
@pytest.mark.parametrize("key", SUB_KEYS)
@pytest.mark.parametrize("value", [0, 100])
def test_substitutions_single_key_leaves_rest_unchecked(
    tmp_path: Path, key: str, value: int
) -> None:
    rules = load_rules([write(tmp_path, _subs(f"QB = {{ {key} = {value} }}\n"))])
    assert rules.substitutions["QB"] == _single_key_rule(key, value)


def test_substitutions_exact_one_side_range_other(tmp_path: Path) -> None:
    text = _subs("QB = { out_percent = 75, min_in_percent = 80 }\n")
    rules = load_rules([write(tmp_path, text)])
    assert rules.substitutions["QB"] == SubstitutionRule(
        out_percent=PercentBound(exact=75), in_percent=PercentBound(minimum=80)
    )


def test_substitutions_min_equals_max_ok(tmp_path: Path) -> None:
    text = _subs("QB = { min_out_percent = 75, max_out_percent = 75 }\n")
    rules = load_rules([write(tmp_path, text)])
    assert rules.substitutions["QB"].out_percent == PercentBound(minimum=75, maximum=75)


def test_substitutions_omitted_is_empty(tmp_path: Path) -> None:
    assert load_rules([write(tmp_path, MINIMAL)]).substitutions == {}


def test_substitutions_layering_override_and_accumulate(tmp_path: Path) -> None:
    a = tmp_path / "a.toml"
    a.write_text(
        "[substitutions]\nQB = { out_percent = 75, in_percent = 80 }\n",
        encoding="utf-8",
    )
    b = tmp_path / "b.toml"
    b.write_text(
        "[substitutions]\nQB = { min_out_percent = 70 }\n"
        "DL = { out_percent = 60, in_percent = 70 }\n",
        encoding="utf-8",
    )
    rules = load_rules([a, b])
    # The later file replaces the whole group — the exact pair is gone.
    assert rules.substitutions["QB"] == SubstitutionRule(
        out_percent=PercentBound(minimum=70)
    )
    assert rules.substitutions["DL"] == exact_substitution(60, 70)  # accumulated
    assert rules == ProfileRules(
        substitutions={
            "QB": SubstitutionRule(out_percent=PercentBound(minimum=70)),
            "DL": exact_substitution(60, 70),
        }
    )


# Percent limits (min 0, max 100, out == in) accepted; every group shares the
# one parser.
@pytest.mark.parametrize("out,in_", [(0, 0), (0, 100), (100, 100)])
def test_substitutions_percent_limits_ok(tmp_path: Path, out: int, in_: int) -> None:
    text = _subs(f"QB = {{ out_percent = {out}, in_percent = {in_} }}\n")
    rules = load_rules([write(tmp_path, text)])
    assert rules.substitutions["QB"] == exact_substitution(out, in_)


# One below 0 / one above 100 rejected for every key; the message names the key.
@pytest.mark.parametrize("key", SUB_KEYS)
@pytest.mark.parametrize("value", [-1, 101])
def test_substitutions_percent_out_of_range(
    tmp_path: Path, key: str, value: int
) -> None:
    text = _subs(f"QB = {{ {key} = {value} }}\n")
    assert problems(tmp_path, text) == [
        f"Invalid '{key}={value}' in section 'substitutions.QB'."
    ]


def test_substitutions_dotted_section(tmp_path: Path) -> None:
    text = "[substitutions.QB]\nin_percent = 200\n"
    assert problems(tmp_path, text) == [
        "Invalid 'in_percent=200' in section 'substitutions.QB'."
    ]


@pytest.mark.parametrize(
    "body",
    [
        "out_percent = 75, min_out_percent = 70",
        "out_percent = 75, max_out_percent = 80",
        "in_percent = 80, min_in_percent = 75",
        "in_percent = 80, max_in_percent = 90",
    ],
)
def test_substitutions_exact_with_bound_same_side_rejected(
    tmp_path: Path, body: str
) -> None:
    assert problems(tmp_path, _subs(f"QB = {{ {body} }}\n")) == [
        "Invalid section 'substitutions.QB'."
    ]


@pytest.mark.parametrize("side", ["out", "in"])
def test_substitutions_min_above_max_rejected(tmp_path: Path, side: str) -> None:
    body = f"min_{side}_percent = 71, max_{side}_percent = 70"  # one past equal
    assert problems(tmp_path, _subs(f"QB = {{ {body} }}\n")) == [
        "Invalid section 'substitutions.QB'."
    ]


# Exact out one above exact in rejected (out == in is accepted by
# test_substitutions_percent_limits_ok).
def test_substitutions_out_above_in_rejected(tmp_path: Path) -> None:
    text = _subs("QB = { out_percent = 81, in_percent = 80 }\n")
    assert problems(tmp_path, text) == ["Invalid section 'substitutions.QB'."]


def test_substitutions_out_vs_in_not_checked_for_ranges(tmp_path: Path) -> None:
    """Only the two exact keys are compared; bounds never are."""
    text = _subs("QB = { min_out_percent = 90, max_in_percent = 80 }\n")
    rules = load_rules([write(tmp_path, text)])
    assert rules.substitutions["QB"] == SubstitutionRule(
        out_percent=PercentBound(minimum=90), in_percent=PercentBound(maximum=80)
    )


def test_substitutions_empty_group_rejected(tmp_path: Path) -> None:
    assert problems(tmp_path, _subs("QB = {}\n")) == [
        "Invalid section 'substitutions.QB'."
    ]


def test_substitutions_unknown_position(tmp_path: Path) -> None:
    text = _subs("zz = { out_percent = 75, in_percent = 80 }\n")
    assert problems(tmp_path, text) == ["Unknown section 'substitutions.zz'."]


def test_substitutions_unknown_group_key(tmp_path: Path) -> None:
    text = _subs("QB = { out_percent = 75, in_percent = 80, foo = 1 }\n")
    assert problems(tmp_path, text) == [
        "Unknown key 'foo' in section 'substitutions.QB'."
    ]


def test_substitutions_not_a_table(tmp_path: Path) -> None:
    assert problems(tmp_path, MINIMAL + "substitutions = 5\n") == [
        "Invalid 'substitutions=5'."
    ]


def test_substitutions_position_not_a_table(tmp_path: Path) -> None:
    assert problems(tmp_path, _subs("QB = 5\n")) == [
        "Invalid 'QB=5' in section 'substitutions'."
    ]


@pytest.mark.parametrize("key", SUB_KEYS)
def test_substitutions_non_integer(tmp_path: Path, key: str) -> None:
    text = _subs(f'QB = {{ {key} = "x" }}\n')
    assert problems(tmp_path, text) == [
        f"Invalid '{key}=x' in section 'substitutions.QB'."
    ]


@pytest.mark.parametrize("value", ["70.0", "true"])
def test_substitutions_float_or_bool_rejected(tmp_path: Path, value: str) -> None:
    """Whole numbers only — a float or boolean is not an integer."""
    text = _subs(f"QB = {{ min_out_percent = {value} }}\n")
    assert problems(tmp_path, text) == [
        f"Invalid 'min_out_percent={value}' in section 'substitutions.QB'."
    ]


def test_min_categories_zero_ok(tmp_path: Path) -> None:
    rules = load_rules([write(tmp_path, "min_categories = 0\n")])
    assert rules.min_categories == 0


def test_rule_min_categories_zero_ok(tmp_path: Path) -> None:
    text = MINIMAL + '[offense.x]\ntime = ">5:00"\nmin_categories = 0\n'
    rules = load_rules([write(tmp_path, text)])
    assert rules.offense_situations[0].min_categories == 0


# ── every shipped league's rules load ─────────────────────────────────────────


@pytest.mark.parametrize("path", shipped_files("*/profile.toml"), ids=shipped_id)
def test_shipped_rules_load(path: Path) -> None:
    _load_rules([path], labels=league_labels(path))


@pytest.mark.parametrize("path", shipped_files("*/profile.toml"), ids=shipped_id)
def test_shipped_rules_ban_the_old_categories(path: Path) -> None:
    """With its league's labels, each file's allowed lists ban exactly what the
    old disallowed lists did: of the categories a side can use, written out
    from docs/formats/prf.md section 2.3.2, offense loses these seven and
    defense none."""
    rules = _load_rules([path], labels=league_labels(path))
    offense = frozenset(range(0x00, 0x1B))
    defense = frozenset({*range(0x00, 0x08), 0x0A, 0x0D, *range(0x10, 0x16)})
    assert offense - rules.offense_allowed_categories == frozenset(
        {
            0x01,  # Razzle Dazzle Run
            0x07,  # Pass Long Left
            0x08,  # Pass Long Middle
            0x17,  # Run Random
            0x18,  # Pass Long Random
            0x19,  # Pass Medium Random
            0x1A,  # Pass Short Random
        }
    )
    assert rules.defense_allowed_categories == defense
